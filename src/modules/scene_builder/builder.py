"""Scene Builder - script + outline -> scene_plan.json."""
from pathlib import Path
from src.llm.factory import create_provider
from src.models.script import Script
from src.models.outline import Outline
from src.models.scene import ScenePlan, SceneChapter, SceneStep
from src.utils.file_io import read_json, write_json
from src.utils.json_parser import parse_json
from src.models.errors import SceneError

from src.utils.prompt_loader import load_prompt
SYSTEM_PROMPT = load_prompt("scene_builder.md")

def build_scene_plan(script_json_path, outline_json_path, workspace_dir, provider=None, max_retries=3):
    if provider is None:
        from src.config import LLM_PROVIDER
        provider = create_provider(LLM_PROVIDER)
    script = Script(**read_json(script_json_path))
    outline = Outline(**read_json(outline_json_path))
    user = _script_text(script) + "\n\n" + _outline_text(outline) + "\n\nOutput ONLY valid JSON with \"chapters\" at top level. No markdown, no explanation:"
    last_err = None
    for a in range(max_retries):
        try:
            resp = provider.chat(messages=[{"role":"user","content":user}], system=SYSTEM_PROMPT, max_tokens=8192)
            data = parse_json(resp)
            if not data:
                raise SceneError("Empty JSON", attempts=a+1)
            plan = _build(data)
            if not plan.chapters:
                raise SceneError("No chapters", attempts=a+1)
            _inject_narration_refs(plan, outline)
            ws = Path(workspace_dir) / "scenes"
            ws.mkdir(parents=True, exist_ok=True)
            sp = str(ws / "scene_plan.json")
            write_json(sp, plan.model_dump())
            for ch in plan.chapters:
                print(f"  {ch.chapter_id}: {len(ch.steps)} steps")
            # Also generate asset manifest for human collaboration
            generate_asset_manifest(sp, workspace_dir)
            return sp
        except SceneError:
            last_err = SceneError("Scene failed", attempts=a+1)
        except Exception as e:
            last_err = SceneError(f"LLM: {e}", attempts=a+1)
        if a < max_retries - 1:
            print(f"  Retry {a+2}/{max_retries}...")
    raise last_err or SceneError("Max retries exceeded")

def _script_text(script):
    lines = []
    for s in script.sections:
        lines.append(f"## {s.title}")
        for n in s.narration:
            lines.append(f"- [{n.id}] ({n.target_seconds}s) {n.text}")
    return "\n".join(lines)

def _outline_text(outline):
    lines = []
    for c in outline.chapters:
        lines.append(f"## {c.chapter_id}: {c.title}\n  Goal: {c.goal}")
        for s in c.steps:
            lines.append(f"  - {s.step_id}: ref={s.narration_ref} goal={s.visual_goal}")
    return "\n".join(lines)

def _build(data):
    if not isinstance(data, dict):
        return ScenePlan(scene_plan_id="scene_001", chapters=[])
    chs_raw = data.get("chapters", [])
    if not chs_raw:
        return ScenePlan(scene_plan_id="scene_001", chapters=[])
    chs = []
    for c in chs_raw:
        ss_raw = c.get("steps") or c.get("scenes") or c.get("scene_steps") or []
        cid = c.get("chapter_id") or c.get("id", f"ch_{len(chs)+1:02d}")
        ss = []
        for i, s in enumerate(ss_raw):
            ss.append(SceneStep(
                step_id=f"{cid}_s{i+1:02d}",
                type=s.get("type", "text"),
                title=s.get("title", f"Step {i+1}"),
                narration_ref=s.get("narration_ref") or s.get("ref") or "",
            ))
        chs.append(SceneChapter(chapter_id=cid, theme=c.get("theme", "dark-tech"), steps=ss))
    return ScenePlan(scene_plan_id="scene_001", chapters=chs)


def _inject_narration_refs(plan, outline):
    """Inject narration_ref from outline steps into scene plan steps by position."""
    outline_steps = []
    for ch in outline.chapters:
        for step in ch.steps:
            outline_steps.append(step.narration_ref)
    idx = 0
    for ch in plan.chapters:
        for step in ch.steps:
            if idx < len(outline_steps):
                step.narration_ref = outline_steps[idx]
            idx += 1


def generate_asset_manifest(scene_plan_path, workspace_dir):
    """Scan scene_plan.json for human-needed assets and create manifest."""
    from pathlib import Path
    from src.models.asset import AssetItem, AssetManifest
    from src.models.scene import ScenePlan
    from src.utils.file_io import read_json, write_json

    plan = ScenePlan(**read_json(scene_plan_path))
    items = []
    idx = 1
    asset_types = {'screenshot_needed': 'screenshot', 'recording_needed': 'recording', 'code_needed': 'code'}

    for ch in plan.chapters:
        for step in ch.steps:
            if step.type in asset_types:
                atype = asset_types[step.type]
                items.append(AssetItem(
                    asset_id=f'asset_{idx:03d}',
                    step_ref=step.step_id,
                    type=atype,
                    description=step.title,
                    target_path=f'assets/{atype}s/{step.step_id}_{idx:03d}.png' if atype=='screenshot'
                        else f'assets/{atype}s/{step.step_id}_{idx:03d}.mp4',
                    ready=False,
                ))
                idx += 1

    manifest = AssetManifest(manifest_id='assets_001', items=items)
    ws = Path(workspace_dir)
    mp = str(ws / 'assets_manifest.json')
    write_json(mp, manifest.model_dump())

    if items:
        print(f'\n  === ASSET MANIFEST ({len(items)} items) ===')
        for item in items:
            emoji = {'screenshot': '📸', 'recording': '🎬', 'code': '📋'}.get(item.type, '📎')
            print(f'  {emoji} [{item.asset_id}] {item.step_ref}: {item.description[:60]}')
            print(f'     -> {item.target_path}')
        print(f'  ================================')

    return mp
