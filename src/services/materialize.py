"""素材收集（Core Service）：文章/目录 → material 池 + knowledge（事实表带源引用）。

对齐 UserWorkflow 5 素材池与资产需求：
- 素材池：material 资产 = materials 列表，收集**追加不覆盖**（新素材 → 版本 +1）
- 事实条目 + 源引用（每条绑定原文，文案引用条目编号 → 编造可检测）
- B 轻量审阅：review_knowledge_fact 排除事实（excluded_ids），排除后不进大纲生成
- AssetRequirement = 素材池上的派生视图（A-005：Scene IR 只声明依赖，不携带生命周期）
- MaterialRequest 三动作（P1 落盘版）：upload/reference → resolved；
  skip → skipped（显式标记"缺口已知但不补"，防 Agent 重复提出）
- 素材缺失不阻塞生成（A-001）
"""

import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from src.core.artifacts import ArtifactStore
from src.core.models import Fact, Knowledge, Material

TEXT_SUFFIXES = {".md", ".txt", ".py", ".json", ".yaml", ".yml", ".toml", ".rst"}
REQUESTS_FILE = "session/material_requests.json"  # runtime entity 归位 §6.1（不污染资产根）
_ASSET_DIR = "assets"
_IMPORTS_DIR = "assets/imports"  # C-038：URL 收集临时区，用完清理（不进入 Artifact）
_URL_TIMEOUT = 20  # 下载/克隆超时（秒），防挂起
_LLM_TIMEOUT = 30  # 知识提取 LLM 调用超时（秒）：超时走 fallback，防 GUI 静默挂死


def _read_texts(source_path: str) -> tuple[str, str, list[str]]:
    """返回 (title, head_text, files)。head_text 是入 LLM 上下文的素材全文
    （1M 上下文放开截断；目录素材全量，单文件每文件上限 20000 字符）。"""
    sp = Path(source_path)
    if not sp.exists():
        raise FileNotFoundError(source_path)
    if sp.is_file():
        text = sp.read_text(encoding="utf-8", errors="ignore")
        title = next((line.lstrip("# ").strip() for line in text.splitlines()
                      if line.startswith("#") and line.strip() != "#"), sp.stem)
        return title, text, [sp.name]
    files = [str(p.relative_to(sp)) for p in sorted(sp.rglob("*"))
             if p.is_file() and p.suffix in TEXT_SUFFIXES][:30]
    head = ""
    for name in files:
        # 1M 上下文（deepseek-v4-flash）：目录素材全量进上下文（不再 10 文件 × 3000 字截断）；
        # 每文件 20000 字符上限仅防极端大文件（真实教程文件远小于此）
        p = sp / name
        head += f"\n--- {name} ---\n" + p.read_text(encoding="utf-8", errors="ignore")[:20000]
    readme = sp / "README.md"
    title = (readme.read_text(encoding="utf-8", errors="ignore").splitlines()[0]
             if readme.exists() else sp.name)
    return title, head, files


def _materials_of(store: ArtifactStore) -> list[dict]:
    """material 内容规范化：池结构（materials 列表）；兼容旧单文档（迁移包一层）。

    返回的列表保证每项都有稳定 id（旧文档按序补 mat_00X，防删除时无法定位）。
    """
    doc = store.read("material")
    if not doc:
        return []
    content = doc.get("content") or {}
    if isinstance(content, dict) and content.get("materials"):
        pool = content["materials"]
    elif isinstance(content, dict) and content.get("title"):
        pool = [content]
    else:
        return []
    used = {m.get("id") for m in pool if m.get("id")}
    counter = 1
    for m in pool:
        if not m.get("id"):
            while f"mat_{counter:03d}" in used:
                counter += 1
            m["id"] = f"mat_{counter:03d}"
            used.add(m["id"])
            counter += 1
    return pool


def material_view(store: ArtifactStore) -> list[dict]:
    """素材池投影（只读派生，供 /api/state 与导出页）：旧单文档自动迁移兼容。

    提取状态：新素材收集时落盘 pending；旧素材（字段缺失）视为 done
    （其事实在 knowledge 中，只是早于状态功能收集）。
    """
    return [{"id": m.get("id", ""), "title": m.get("title", ""),
             "source": m.get("source", ""), "source_type": m.get("source_type", ""),
             "collected_at": m.get("collected_at", ""),
             "extraction": m.get("extraction", "done"),
             "extraction_error": m.get("extraction_error", "")}
            for m in _materials_of(store)]


def collect(source_path: str, store: ArtifactStore, llm=None, *,
            source_reference: str | None = None,
            source_type: str | None = None,
            collected_at: str | None = None) -> dict:
    """素材收集 → 追加进素材池 + 知识事实合并（同步完整路径：测试/CLI 用）。

    C-038 provenance 边界：source_reference 提供时写入 Material.source
    （URL/文件名），**禁止本地工程路径进入 Artifact**。
    池语义：material 版本 +1 → 知识重提取（追加去重）→ 下游 stale（C-036）。
    GUI 走异步路径（/api/material）：_collect_source 立即返回，extract_knowledge 后台跑。
    """
    r = _collect_source(source_path, store, source_reference=source_reference,
                        source_type=source_type, collected_at=collected_at)
    added = extract_knowledge(store, r["material_id"], r["title"], r["head"], llm)
    return {"ok": True, "title": r["title"], "facts": added}


def _collect_source(source_path: str, store: ArtifactStore, *,
                    source_reference: str | None = None,
                    source_type: str | None = None,
                    collected_at: str | None = None) -> dict:
    """只收集素材（下载/读文件 + 写入池），不提取知识——快速返回，供后台异步提取。

    返回 material_id / title / head（head 是入 LLM 的素材摘录，后台提取用）。
    """
    title, head, files = _read_texts(source_path)
    pool = _materials_of(store)
    used = {m.get("id") for m in pool}
    n = 1
    while f"mat_{n:03d}" in used:
        n += 1
    mat = Material(
        id=f"mat_{n:03d}",
        title=title,
        source_type=source_type or ("file" if len(files) == 1 else "dir"),
        source=source_reference or str(Path(source_path).resolve()),
        size_chars=len(head), file_count=len(files), files=files,
        collected_at=collected_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        extraction="pending",
        head=head,  # LLM 上下文快照（全文，1M 窗口内）：重试提取无需重新下载/读取
    )
    # 池直写 dict（不经 MaterialPool 再校验）：旧素材缺新字段 → 默认值注入会把
    # 历史素材误标 pending（material_view 对缺字段按 done 兜底，见上）
    store.write("material", {"materials": [*pool, mat.model_dump()]})
    return {"material_id": mat.id, "title": title, "head": head}


def extract_knowledge(store: ArtifactStore, material_id: str, title: str | None = None,
                      head: str | None = None, llm=None) -> int:
    """后台提取主体：事实提取 → 绑定素材 → 合并去重 → 写 knowledge（版本 +1）。

    同步可调（collect 组合）；GUI 异步路径由 server 后台任务调用。
    title/head 缺省时从素材记录取（重试路径：head 快照，无需重新下载）。
    失败语义（2026-08-04 裁决）：**不写占位事实** → 素材标记 failed + 原因，
    返回 0，永不抛（后台任务总会完成）。知识只含真实提取的事实。
    """
    if title is None or head is None:
        mat = _material_of(store, material_id)
        title, head = mat["title"], mat.get("head") or ""
    try:
        new_facts = _extract_facts(title, head, llm)
        for f in new_facts:
            f.material_id = material_id  # 事实绑定素材（删除素材 → 精确清除其事实）
        merged, added = _merge_facts(_facts_of(store), new_facts)
        kn = store.read("knowledge")
        store.write("knowledge",
                    Knowledge(title=(kn["content"].get("title", "") if kn else title),
                              facts=merged,
                              excluded_ids=_excluded_ids_of(store)).model_dump(),
                    generated_from=[{"artifact": "material",
                                     "version": store.current_version("material")}])
        _set_extraction(store, material_id, "done")
        return added
    except Exception as e:
        _set_extraction(store, material_id, "failed", str(e)[:200])
        print(f"[materialize] 知识提取失败（{material_id}）: {e}", file=sys.stderr)
        return 0


def _material_of(store: ArtifactStore, material_id: str) -> dict:
    for m in _materials_of(store):
        if m.get("id") == material_id:
            return m
    raise KeyError(f"未知素材: {material_id}")


def _set_extraction(store: ArtifactStore, material_id: str, status: str,
                    error: str = "") -> None:
    """素材提取状态写（update_content：不 bump 版本 — 状态不是内容创作，C-036 稳定）。"""
    pool = _materials_of(store)
    for m in pool:
        if m.get("id") == material_id:
            m["extraction"] = status
            m["extraction_error"] = error
            break
    else:
        raise KeyError(f"未知素材: {material_id}")
    store.update_content("material", {"materials": pool})


def retry_extraction(store: ArtifactStore, material_id: str, llm=None) -> int:
    """重试知识提取：读回素材记录里的 head 快照重跑（无需重新上传）。"""
    _material_of(store, material_id)  # 存在性校验（未知素材 → KeyError）
    return extract_knowledge(store, material_id, llm=llm)


def _facts_of(store: ArtifactStore) -> list[dict]:
    doc = store.read("knowledge")
    return list((doc.get("content") or {}).get("facts", [])) if doc else []


def _excluded_ids_of(store: ArtifactStore) -> list[str]:
    doc = store.read("knowledge")
    return list((doc.get("content") or {}).get("excluded_ids", [])) if doc else []


def _merge_facts(existing: list[dict], new_facts: list[Fact]) -> tuple[list[dict], int]:
    """知识合并：statement 相同跳过（去重）；新事实重编号接续（LLM 每次从 f_001 起，防碰撞）。"""
    seen = {f.get("statement") for f in existing}
    added: list[dict] = []
    for f in new_facts:
        if f.statement in seen:
            continue
        seen.add(f.statement)
        added.append(f.model_dump())
    start = len(existing) + 1
    merged = [*existing]
    for i, f in enumerate(added):
        f["id"] = f"f_{start + i:03d}"
        merged.append(f)
    return merged, len(added)


def review_knowledge_fact(store: ArtifactStore, fact_id: str, excluded: bool = True) -> dict:
    """B 轻量审阅：排除/恢复知识事实（写操作，落盘知识资产）。

    排除 → knowledge 版本 +1 → 大纲需重做（移除的事实不再进入大纲生成）。
    """
    doc = store.read("knowledge")
    if not doc:
        raise KeyError("knowledge 不存在，先收集素材")
    content = doc["content"]
    if not any(f.get("id") == fact_id for f in content.get("facts", [])):
        raise KeyError(f"未知事实: {fact_id}")
    excluded_ids = set(content.get("excluded_ids", []))
    if excluded:
        excluded_ids.add(fact_id)
    else:
        excluded_ids.discard(fact_id)
    content["excluded_ids"] = sorted(excluded_ids)
    store.write("knowledge", content, generated_from=doc.get("generated_from"))
    return {"ok": True, "fact_id": fact_id, "excluded": excluded}


def _material_delete_impact(store: ArtifactStore, material_id: str) -> dict:
    """删除影响派生（只读）：素材事实是否已被大纲引用 → fresh / chained 判定。"""
    pool = _materials_of(store)
    target = next((m for m in pool if m.get("id") == material_id), None)
    if target is None:
        raise KeyError(f"未知素材: {material_id}")
    victim_ids = {f["id"] for f in _facts_of(store)
                  if f.get("material_id") == material_id}
    ref_chapters: list[str] = []
    outline = store.read("outline")
    if outline:
        for ch in outline["content"].get("chapters", []):
            if set(ch.get("fact_refs", [])) & victim_ids:
                ref_chapters.append(str(ch.get("title", "?")))
    return {"material_id": material_id, "title": target.get("title", ""),
            "removed_facts": len(victim_ids),
            "impact": "chained" if ref_chapters else "fresh",
            "referenced_by": ref_chapters}


def material_delete_preview(store: ArtifactStore, material_id: str) -> dict:
    """删除影响查询（只读，供确认弹窗）：fresh = 刚导入未消化；chained = 下游已引用。"""
    return _material_delete_impact(store, material_id)


def remove_material(store: ArtifactStore, material_id: str) -> dict:
    """删除素材（分情况）：素材 + 其事实一起移除；排除记录清理；版本 +1 → 下游 stale。

    - fresh：事实未被大纲引用（刚导入）→ 轻量后果
    - chained：事实已被大纲引用 → 大纲/脚本/场景…整链需重做
    旧事实（material_id=None，迁移遗留）不归属任何素材，删除时保留。
    """
    impact = _material_delete_impact(store, material_id)
    pool = _materials_of(store)
    facts = _facts_of(store)
    victim_ids = {f["id"] for f in facts if f.get("material_id") == material_id}

    new_pool = [m for m in pool if m.get("id") != material_id]
    new_facts = [f for f in facts if f.get("material_id") != material_id]
    excluded = [e for e in _excluded_ids_of(store) if e not in victim_ids]
    kn = store.read("knowledge")
    store.write("material", {"materials": new_pool})  # 直写 dict：防旧素材默认值注入（见 _collect_source）
    store.write("knowledge",
                Knowledge(title=(kn["content"].get("title", "") if kn else ""),
                          facts=new_facts, excluded_ids=excluded).model_dump(),
                generated_from=[{"artifact": "material",
                                 "version": store.current_version("material")}])
    return {"ok": True, **{k: impact[k] for k in
                           ("material_id", "title", "removed_facts", "impact", "referenced_by")}}


def collect_from_url(url: str, store: ArtifactStore, llm=None, *, _fetch=None) -> dict:
    """URL 素材收集（同步完整路径）：收集 → 知识提取。

    GUI 走异步路径（/api/material）：_collect_from_url_source 立即返回，后台提取。
    """
    r = _collect_from_url_source(url, store, _fetch=_fetch)
    added = extract_knowledge(store, r["material_id"], r["title"], r["head"], llm)
    return {"ok": True, "title": r["title"], "facts": added}


def _collect_from_url_source(url: str, store: ArtifactStore, *, _fetch=None) -> dict:
    """URL 收集（只写池，不提取知识）：GitHub clone / 下载 → 临时区清理。

    - 收集到 <workspace>/assets/imports/ 临时区，收集后清理（临时区不残留）
    - Material.source = url（source_reference）；工程路径不进 Artifact（C-038）
    - 失败不落资产：收集失败 → 抛错，_collect_source 未执行（E-005 语义延续）
    """
    imports_dir = store.root / _IMPORTS_DIR
    imports_dir.mkdir(parents=True, exist_ok=True)
    local, kind = (_fetch or _fetch_from_url)(url, imports_dir)
    try:
        return _collect_source(str(local), store, source_reference=url, source_type=kind)
    finally:
        if local.is_dir():
            shutil.rmtree(local, ignore_errors=True)
        else:
            local.unlink(missing_ok=True)


def _fetch_from_url(url: str, dest_dir: Path) -> tuple[Path, str]:
    """返回 (本地路径, source_type)：GitHub repo → clone 语义；其他 → 下载语义。

    错误用户化（C-038）：不暴露本地路径/堆栈给 GUI。
    """
    if url.startswith(("https://github.com/", "http://github.com/")):
        name = (url.rstrip("/").rsplit("/", 1)[-1].replace(".git", "")
                or "repo")
        target = dest_dir / f"{name}"
        try:
            subprocess.run(["git", "clone", "--depth", "1", "--quiet", url, str(target)],
                           check=True, capture_output=True, timeout=_URL_TIMEOUT * 5)
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as e:
            raise ValueError("无法克隆该仓库（地址不可达或超时）") from e
        return target, "github"
    target = dest_dir / "url_material"
    try:
        with urllib.request.urlopen(url, timeout=_URL_TIMEOUT) as resp:
            data = resp.read()
    except Exception:
        raise ValueError("无法访问该地址（网络不可达或超时）") from None
    if len(data) > 2_000_000:  # 大小上限：2MB，防异常大文件（大素材走文件上传）
        raise ValueError("素材过大（>2MB），请使用文件上传")
    target.write_bytes(data)
    return target, "url"


def _extract_facts(title: str, head: str, llm) -> list[Fact]:
    """LLM 提取事实表（带源引用）。失败**抛错**（不产占位事实 — 2026-08-04 裁决），
    由 extract_knowledge 捕获 → 素材标记 failed。

    失败可见化：解析失败打 stderr（不静默），否则 failed 与成功无法区分。
    """
    if llm is None:
        raise ValueError("未配置 LLM，无法提取知识事实")
    last_err: Exception | None = None
    for attempt in range(2):  # DeepSeek 偶发空响应 → 重试一次
        try:
            import json

            from src.utils.json_parser import extract_json
            sys_prompt = ("你是技术事实提取器。只输出 JSON 数组，每项："
                          '{"id": "f_001", "statement": "事实陈述", "source_ref": "素材中出处"}。'
                          "只提取原文出现的事实，不推断、不编造。")

            def _call():
                # 输入全文（1M 上下文，不再 4000 字符截断）：模型看全文提取，
                # 千字文章/多文件目录完整进入上下文（max_tokens=4000 为输出预算）
                return llm.chat(messages=[{"role": "user",
                                           "content": f"素材标题《{title}》\n{head}"}],
                                system=sys_prompt, max_tokens=4000)

            # 线程超时：LLM 端点慢/挂时最多等 _LLM_TIMEOUT，超时走 failed（不静默阻塞 UI）
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(_call)
                resp = future.result(timeout=_LLM_TIMEOUT)
            data = json.loads(extract_json(resp))
            if isinstance(data, list) and data:
                facts = [Fact(**{k: v for k, v in f.items() if k in Fact.model_fields})
                         for f in data if isinstance(f, dict)][:10]
                if facts:
                    return facts
            raise ValueError(f"LLM 返回非事实数组: {str(data)[:120]}")
        except Exception as e:
            last_err = e
            # 区分"空响应"与"非 JSON"：二者报错相同（json.loads("")），
            # 但修复手段不同（max_tokens vs prompt）——必须能看出是哪种
            if "resp" in locals() and not str(resp).strip():
                detail = f"LLM 返回空内容（HTTP 200 但 content 为空）: {type(e).__name__}"
            else:
                detail = f"{type(e).__name__}: {str(e)[:120]}"
            print(f"[materialize] facts 提取失败（重试 {attempt + 1}/2）: {detail}",
                  file=sys.stderr)
    raise last_err  # type: ignore[misc]


def asset_requirements(store: ArtifactStore) -> list[dict]:
    """AssetRequirement 派生视图：从 scene 的 reference 声明聚合（A-005）。

    只读计算，不写入资产文档；scene 缺失时返回空（素材需求未产生）。
    """
    scene = store.read("scene")
    if not scene:
        return []
    content = scene["content"]
    refs = [b for b in content.get("body", []) if b.get("kind") == "reference"]
    return [{
        "asset_id": b["source"],
        "description": b.get("content") or b["source"],
        "status": "requested",
        "referenced_by": [scene["content"].get("step_id", "?")],
    } for b in refs]


def _load_requests(store: ArtifactStore) -> dict[str, dict]:
    p = store.root / REQUESTS_FILE
    if not p.exists():
        return {}
    try:
        return {r["asset_id"]: r for r in json.loads(p.read_text(encoding="utf-8"))}
    except (json.JSONDecodeError, KeyError):
        return {}


def _save_requests(store: ArtifactStore, requests: dict[str, dict]) -> None:
    p = store.root / REQUESTS_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(list(requests.values()), ensure_ascii=False, indent=2),
                 encoding="utf-8")


def _request_id(asset_id: str) -> str:
    return f"mr_{asset_id}"  # 稳定 id：由 asset_id 派生（投影可重现）


def material_requests(store: ArtifactStore) -> list[dict]:
    """MaterialRequest 投影（只读派生，不写盘）：scene 引用需求 + 用户响应合并。

    未响应需求 → status=open（派生默认，无需落盘）；
    已响应 → 文件中的 status/annotation（refresh 后保持，P1 Case 2）。
    """
    known = _load_requests(store)
    out = []
    for req in asset_requirements(store):
        asset_id = req["asset_id"]
        r = known.get(asset_id)
        out.append({
            "request_id": _request_id(asset_id),
            "asset_id": asset_id,
            "target": {"artifact_id": "script",
                       "step_id": (req["referenced_by"] or ["?"])[0]},
            "type": "visual_reference",
            "description": req["description"],
            "status": r["status"] if r else "open",
            "annotation": (r or {}).get("annotation", ""),
        })
    return out


def resolve_material_request(store: ArtifactStore, request_id: str, action: str,
                             note: str = "") -> dict:
    """MaterialRequest 三动作（写操作，落盘 material_requests.json）。

    upload / reference → resolved（用户已响应）；
    skip → skipped（显式标记"缺口已知但不补"，防 Agent 重复提出）。
    """
    if action not in {"upload", "reference", "skip"}:
        raise ValueError("action 必须是 upload/reference/skip")
    requests = _load_requests(store)
    asset_id = request_id[3:] if request_id.startswith("mr_") else request_id
    if asset_id not in requests:
        # 首次响应：从当前派生需求创建记录（未响应时投影默认 open，无需落盘）
        active = {r["asset_id"] for r in material_requests(store)}
        if asset_id not in active:
            raise KeyError(f"未知素材请求: {request_id}")
        requests[asset_id] = {"request_id": request_id, "asset_id": asset_id,
                              "status": "open", "annotation": ""}
    requests[asset_id]["status"] = "resolved" if action != "skip" else "skipped"
    requests[asset_id]["annotation"] = note
    _save_requests(store, requests)
    return {"request_id": request_id, "action": action,
            "status": requests[asset_id]["status"], "note": note}


def upload_material(store: ArtifactStore, request_id: str, file_path: str) -> dict:
    """上传素材：文件复制到 workspace/assets/，请求 → resolved（P1 Action 1）。"""
    src = Path(file_path)
    if not src.exists():
        raise FileNotFoundError(file_path)
    asset_dir = store.root / _ASSET_DIR
    asset_dir.mkdir(exist_ok=True)
    target = asset_dir / f"{request_id.replace('/', '_')}_{src.name}"
    shutil.copyfile(src, target)
    return resolve_material_request(store, request_id, "upload",
                                    note=str(target.relative_to(store.root)))
