"""Context Manager - stage-aware document loading."""
from pathlib import Path

STAGE_DOCS = {
    "normalize": [],
    "plan_script": ["source/source.md"],
    "build_scene": ["planning/script.md", "planning/outline.json"],
    "generate_chapters": ["scenes/scene_plan.json"],
    "generate_audio": ["planning/script.json"],
    "render_video": ["chapters/"],
}

def load_stage_context(stage: str, workspace_dir: str) -> dict:
    ws = Path(workspace_dir)
    ctx = {}
    for doc_rel in STAGE_DOCS.get(stage, []):
        dp = ws / doc_rel
        if dp.is_file():
            ctx[doc_rel] = dp.read_text(encoding="utf-8")
        elif dp.is_dir():
            ctx[doc_rel] = f"[dir: {len(list(dp.iterdir()))} files]"
    return ctx
