"""素材收集（Core Service）：文章/目录 → material + knowledge（事实表带源引用）。

对齐 UserWorkflow 5 素材池与资产需求：
- 事实条目 + 源引用（每条绑定原文，文案引用条目编号 → 编造可检测）
- AssetRequirement = 素材池上的派生视图（A-005：Scene IR 只声明依赖，不携带生命周期）
- MaterialRequest 三动作（P1 落盘版）：upload/reference → resolved；
  skip → skipped（显式标记"缺口已知但不补"，防 Agent 重复提出）
- 素材缺失不阻塞生成（A-001）
"""

import json
import shutil
import sys
from pathlib import Path

from src.core.artifacts import ArtifactStore
from src.core.models import Fact, Knowledge, Material

TEXT_SUFFIXES = {".md", ".txt", ".py", ".json", ".yaml", ".yml", ".toml", ".rst"}
REQUESTS_FILE = "session/material_requests.json"  # runtime entity 归位 §6.1（不污染资产根）
_ASSET_DIR = "assets"


def _read_texts(source_path: str) -> tuple[str, str, list[str]]:
    """返回 (title, head_text, files)。head_text 是入 LLM 上下文的素材摘录。"""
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
    for name in files[:10]:
        p = sp / name
        head += f"\n--- {name} ---\n" + p.read_text(encoding="utf-8", errors="ignore")[:3000]
    readme = sp / "README.md"
    title = (readme.read_text(encoding="utf-8", errors="ignore").splitlines()[0]
             if readme.exists() else sp.name)
    return title, head, files


def collect(source_path: str, store: ArtifactStore, llm=None) -> dict:
    """素材收集 → material.json + knowledge.json（依赖 material 带版本）。"""
    title, head, files = _read_texts(source_path)
    mat = Material(title=title, source_type="file" if len(files) == 1 else "dir",
                   source=str(Path(source_path).resolve()), size_chars=len(head),
                   file_count=len(files), files=files)
    store.write("material", mat.model_dump())

    facts = _extract_facts(title, head, llm)
    knowledge = Knowledge(title=title, facts=facts)
    store.write("knowledge", knowledge.model_dump(),
                generated_from=[{"artifact": "material", "version": store.current_version("material")}])
    return {"ok": True, "title": title, "facts": len(facts)}


def _extract_facts(title: str, head: str, llm) -> list[dict]:
    """LLM 提取事实表（带源引用）；无 LLM 或失败 → 最小 fallback（标题 + 素材头）。

    失败可见化：解析失败打 stderr（不静默），否则 fallback 与成功无法区分。
    """
    if llm is not None:
        for _ in range(2):  # DeepSeek 偶发空响应 → 重试一次
            try:
                import json

                from src.utils.json_parser import extract_json
                sys_prompt = ("你是技术事实提取器。只输出 JSON 数组，每项："
                              '{"id": "f_001", "statement": "事实陈述", "source_ref": "素材中出处"}。'
                              "只提取原文出现的事实，不推断、不编造。")
                resp = llm.chat(messages=[{"role": "user",
                                           "content": f"素材标题《{title}》\n{head[:4000]}"}],
                                system=sys_prompt, max_tokens=2000)
                data = json.loads(extract_json(resp))
                if isinstance(data, list) and data:
                    facts = [Fact(**{k: v for k, v in f.items() if k in Fact.model_fields})
                             for f in data if isinstance(f, dict)][:10]
                    if facts:
                        return facts
                raise ValueError(f"LLM 返回非事实数组: {str(data)[:120]}")
            except Exception as e:
                print(f"[materialize] facts 提取失败（重试 {_ + 1}/2），走 fallback: "
                      f"{type(e).__name__}: {str(e)[:120]}", file=sys.stderr)
    return [Fact(id="f_001", statement=f"素材《{title}》已收录，共 {len(head)} 字",
                 source_ref="material/head")]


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
