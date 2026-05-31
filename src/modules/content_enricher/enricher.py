"""Content Enricher - scene plan + info_pool -> enriched HTML per step."""
from pathlib import Path
from src.llm.factory import create_provider
from src.models.scene import ScenePlan
from src.models.outline import Outline
from src.utils.file_io import read_text, read_json, write_json
from src.utils.json_parser import parse_json
from src.utils.prompt_loader import load_prompt


SYSTEM_PROMPT = load_prompt("enricher.md")


def enrich_scenes(scene_plan_path, workspace_dir, provider=None, max_retries=3):
    """Generate enriched HTML for each step in the scene plan.

    Returns path to enriched_scenes.json.
    """
    if provider is None:
        from src.config import LLM_PROVIDER
        provider = create_provider(LLM_PROVIDER)

    ws = Path(workspace_dir)
    scene = ScenePlan(**read_json(scene_plan_path))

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
        source_text = read_text(str(source_path))[:6000]

    # Build per-chapter enrichment requests
    enriched_steps = []
    for ch in scene.chapters:
        pool = info_pool_map.get(ch.chapter_id, [])
        pool_str = "\n".join(f"- {p}" for p in pool) if pool else ""

        steps_context = []
        for step in ch.steps:
            steps_context.append(
                f"  {step.narration_ref}: type={step.type}, title=\"{step.title}\""
            )
        steps_text = "\n".join(steps_context)

        user = f"""## Chapter
{ch.chapter_id}: {chapter_title_map.get(ch.chapter_id, '')}

## Info Pool
{pool_str or '(none)'}

## Steps
{steps_text}

## Source Article (excerpt)
{source_text[:3000]}

Output a JSON array of {{"step_id": "...", "html": "..."}} for each step."""

        last_err = None
        for attempt in range(max_retries):
            try:
                resp = provider.chat(
                    messages=[{"role": "user", "content": user}],
                    system=SYSTEM_PROMPT,
                    max_tokens=4096,
                )
                data = parse_json(resp)
                if isinstance(data, list):
                    for item in data:
                        item.setdefault("step_id", "")
                        item.setdefault("html", "")
                        enriched_steps.append(item)
                elif isinstance(data, dict) and "steps" in data:
                    for item in data["steps"]:
                        item.setdefault("step_id", "")
                        item.setdefault("html", "")
                        enriched_steps.append(item)
                else:
                    # Fallback: just use title
                    for step in ch.steps:
                        enriched_steps.append({
                            "step_id": step.step_id,
                            "html": f'<div class="step-content"><div class="step-title">{step.title}</div></div>',
                        })
                break
            except Exception as e:
                last_err = e
                if attempt < max_retries - 1:
                    print(f"  Enricher retry {attempt+2}/{max_retries}...")
        else:
            # All retries exhausted
            for step in ch.steps:
                enriched_steps.append({
                    "step_id": step.step_id,
                    "html": f'<div class="step-content"><div class="step-title">{step.title}</div></div>',
                })

    # Write output
    enriched_path = ws / "scenes" / "enriched_scenes.json"
    enriched_path.parent.mkdir(parents=True, exist_ok=True)
    write_json(str(enriched_path), {"steps": enriched_steps})
    print(f"  Enriched: {len(enriched_steps)} steps")
    return str(enriched_path)
