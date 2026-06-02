"""Content Enricher - scene plan + info_pool -> enriched HTML per step.
Processes one step at a time for reliability and speed.
"""
from pathlib import Path
from src.llm.factory import create_provider
from src.models.scene import ScenePlan
from src.models.outline import Outline
from src.utils.file_io import read_text, read_json, write_json
from src.utils.json_parser import parse_json
from src.utils.prompt_loader import load_prompt


SYSTEM_PROMPT = load_prompt("enricher.md")


def enrich_scenes(scene_plan_path, workspace_dir, provider=None, max_retries=2, callbacks=None):
    """Generate enriched HTML for each step in the scene plan.

    Returns path to enriched_scenes.json.
    """
    cb = callbacks
    if provider is None:
        from src.config import LLM_PROVIDER
        provider = create_provider(LLM_PROVIDER)

    ws = Path(workspace_dir)
    scene = ScenePlan(**read_json(scene_plan_path))

    # Load narration text from script
    nar_map = {}
    script_path = ws / "planning" / "script.json"
    if script_path.exists():
        try:
            from src.models.script import Script
            script = Script(**read_json(str(script_path)))
            for sec in script.sections:
                for n in sec.narration:
                    nar_map[n.id] = n.text
        except Exception:
            pass

    # Load outline for info_pool
    outline_path = ws / "planning" / "outline.json"
    info_pool_map = {}
    chapter_title_map = {}
    if outline_path.exists():
        try:
            outline = Outline(**read_json(str(outline_path)))
            for ch in outline.chapters:
                info_pool_map[ch.chapter_id] = ch.info_pool
                chapter_title_map[ch.chapter_id] = ch.title
        except Exception:
            pass

    # Load source for original article details
    source_text = ""
    source_path = ws / "source" / "source.md"
    if source_path.exists():
        source_text = read_text(str(source_path))[:4000]

    total = sum(len(ch.steps) for ch in scene.chapters)
    enriched_steps = []
    done = 0

    for ch in scene.chapters:
        pool = info_pool_map.get(ch.chapter_id, [])
        pool_str = "\n".join(f"- {p}" for p in pool) if pool else "(none)"
        ch_title = chapter_title_map.get(ch.chapter_id, "")

        for step in ch.steps:
            nar_text = nar_map.get(step.narration_ref, step.title)
            user = f"""Chapter: {ch_title}
Info Pool:
{pool_str}

Step type: {step.type}
Narration: {nar_text}
Source: {source_text[:1500]}

Return JSON: {{"step_id": "{step.step_id}", "html": "..."}}"""

            for attempt in range(max_retries):
                try:
                    resp = provider.chat(
                        messages=[{"role": "user", "content": user}],
                        system=SYSTEM_PROMPT,
                        max_tokens=2048,
                    )
                    data = parse_json(resp)
                    if isinstance(data, dict) and "html" in data:
                        enriched_steps.append({
                            "step_id": step.step_id,
                            "html": data["html"],
                        })
                        break
                    elif isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
                        enriched_steps.append({
                            "step_id": step.step_id,
                            "html": data[0].get("html", ""),
                        })
                        break
                    else:
                        if attempt == max_retries - 1:
                            enriched_steps.append(_title_only(step))
                except Exception:
                    if attempt == max_retries - 1:
                        enriched_steps.append(_title_only(step))
            done += 1
            if cb:
                cb.on_log("info", f"Enriching: {done}/{total}")
            elif done % 5 == 0:
                print(f"  Enriching: {done}/{total}")

    # Write output
    enriched_path = ws / "scenes" / "enriched_scenes.json"
    enriched_path.parent.mkdir(parents=True, exist_ok=True)
    write_json(str(enriched_path), {"steps": enriched_steps})
    rich = sum(1 for s in enriched_steps if "step-body" in s["html"] or "compare-row" in s["html"] or "flow-node" in s["html"] or "hero-num" in s["html"] or "code-block" in s["html"])
    print(f"  Enriched: {len(enriched_steps)} steps ({rich} rich, {len(enriched_steps) - rich} title-only)")
    return str(enriched_path)


def _title_only(step):
    return {
        "step_id": step.step_id,
        "html": f'<div class="step-content"><div class="step-title">{step.title}</div></div>',
    }
