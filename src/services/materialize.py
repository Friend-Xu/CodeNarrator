"""素材收集（Core Service）：文章/目录 → material + knowledge（事实表带源引用）。

对齐 UserWorkflow 5 素材池与资产需求：
- 事实条目 + 源引用（每条绑定原文，文案引用条目编号 → 编造可检测）
- AssetRequirement = 素材池上的派生视图（A-005：Scene IR 只声明依赖，不携带生命周期）
- MaterialRequest 三动作：上传（必须确认）/ 使用示意（默认可用、可替换）/ 跳过（占位符渲染、请求保持 open）
- 素材缺失不阻塞生成（A-001）
"""

import sys
from pathlib import Path

from src.core.artifacts import ArtifactStore
from src.core.models import Fact, Knowledge, Material

TEXT_SUFFIXES = {".md", ".txt", ".py", ".json", ".yaml", ".yml", ".toml", ".rst"}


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
                                system=sys_prompt, max_tokens=1000)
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


def resolve_material(store: ArtifactStore, asset_id: str, action: str) -> dict:
    """MaterialRequest 三动作（会话态，不写资产文档）。

    upload: 必须确认（调用方负责确认流）；ai: 示意默认可用、可替换；
    skip: 占位符渲染、请求保持 open（不标记 resolved）。
    """
    if action not in {"upload", "ai", "skip"}:
        raise ValueError("action 必须是 upload/ai/skip")
    return {
        "asset_id": asset_id,
        "action": action,
        "status": "resolved" if action in {"upload", "ai"} else "open",
        "note": "占位符渲染，素材后补" if action == "skip" else "AI 示意可替换",
    }
