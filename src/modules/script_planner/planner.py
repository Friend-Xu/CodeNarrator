"""Script Planner - source article to narration script + chapter outline.

Module 2 of 6: source.md -> script.json + outline.json
"""

from pathlib import Path
from src.llm.base import LLMProvider
from src.llm.factory import create_provider
from src.models.script import Script, ScriptSection, NarrationItem
from src.models.outline import Outline, OutlineChapter, OutlineStep
from src.utils.file_io import read_text, write_text, write_json
from src.utils.json_parser import parse_json
from src.models.errors import ScriptError


from src.utils.prompt_loader import load_prompt
SYSTEM_PROMPT = load_prompt("script_planner.md")
PERSONA = load_prompt("persona.md")


def plan_script(
    source_md_path: str,
    workspace_dir: str,
    provider: LLMProvider | None = None,
    audience: str = "developer",
    tone: str = "technical",
    language: str = "zh-CN",
    max_retries: int = 3,
) -> tuple[str, str]:
    """Generate narration script + chapter outline from source.md.

    Returns (script_json_path, outline_json_path).
    """
    if provider is None:
        from src.config import LLM_PROVIDER
        provider = create_provider(LLM_PROVIDER)

    source_text = read_text(source_md_path)

    user_prompt = (
        f"## Source\n\n{source_text}\n\n"
        f"## Config\n\n"
        f"- Audience: {audience}\n"
        f"- Tone: {tone}\n"
        f"- Language: {language}\n\n"
        f"Output JSON only (script + outline)."
    )

    last_error = None
    for attempt in range(max_retries):
        try:
            response = provider.chat(
                messages=[{"role": "user", "content": user_prompt}],
                system=SYSTEM_PROMPT.replace("{persona}", PERSONA),
                max_tokens=8192,
            )
            data = parse_json(response)
            if not data:
                raise ScriptError("LLM returned empty JSON", attempts=attempt + 1)

            script_data = data.get("script", data)
            outline_data = data.get("outline", data)

            script = _build_script(script_data)
            outline = _build_outline(outline_data, script)
            _validate_refs(outline, script)

            # Write output files
            ws = Path(workspace_dir) / "planning"
            ws.mkdir(parents=True, exist_ok=True)

            sp = str(ws / "script.json")
            op = str(ws / "outline.json")
            mp = str(ws / "script.md")

            write_json(sp, script.model_dump())
            write_json(op, outline.model_dump())
            write_text(mp, _script_to_markdown(script))

            print(f"  Script: {len(script.sections)} sections")
            print(f"  Outline: {len(outline.chapters)} chapters")
            return sp, op

        except ScriptError:
            last_error = ScriptError(
                "Script planning failed", attempts=attempt + 1)
        except Exception as e:
            last_error = ScriptError(
                f"LLM error: {e}", model=provider.provider_name, attempts=attempt + 1)

        if attempt < max_retries - 1:
            print(f"  Retry {attempt + 2}/{max_retries}...")

    raise last_error or ScriptError(f"Max retries ({max_retries}) exceeded")


def _build_script(data: dict) -> Script:
    """Build Script model from LLM output."""
    sections_raw = data.get("sections", [data]) if isinstance(data, dict) else []
    sections = []
    for sec in sections_raw:
        narr_raw = sec.get("narration", [])
        items = [
            NarrationItem(
                id=n.get("id", f"n_{i:03d}"),
                text=n.get("text", ""),
                target_seconds=n.get("target_seconds", 8),
            )
            for i, n in enumerate(narr_raw)
        ]
        sections.append(ScriptSection(
            section_id=sec.get("section_id", f"sec_{len(sections) + 1:02d}"),
            title=sec.get("title", ""),
            narration=items,
        ))
    return Script(script_id="script_001", sections=sections)


def _build_outline(data: dict, script: Script) -> Outline:
    """Build Outline model from LLM output."""
    chapters_raw = data.get("chapters", [data]) if isinstance(data, dict) else []
    chapters = []
    for ch in chapters_raw:
        steps_raw = ch.get("steps", [])
        cid = ch.get("chapter_id", f"ch_{len(chapters) + 1:02d}")
        steps = [
            OutlineStep(
                step_id=s.get("step_id", f"{cid}_s{i:02d}"),
                narration_ref=s.get("narration_ref", ""),
                visual_goal=s.get("visual_goal", s.get("goal", "")),
                interaction=s.get("interaction", "fade_in"),
                duration_sec=s.get("duration_sec", s.get("duration", 10)),
                asset_refs=s.get("asset_refs", s.get("assets", [])),
            )
            for i, s in enumerate(steps_raw)
        ]
        info_pool = ch.get("info_pool", [])
        if isinstance(info_pool, str):
            info_pool = [info_pool]
        chapters.append(OutlineChapter(
            chapter_id=cid,
            title=ch.get("title", ""),
            goal=ch.get("goal", ""),
            steps=steps,
            info_pool=info_pool,
        ))
    return Outline(outline_id="outline_001", chapters=chapters)


def _validate_refs(outline: Outline, script: Script) -> None:
    """Check all narration_ref values exist in script."""
    valid_ids = {n.id for sec in script.sections for n in sec.narration}
    for ch in outline.chapters:
        for step in ch.steps:
            if step.narration_ref and step.narration_ref not in valid_ids:
                print(f"  ! {step.step_id}: ref '{step.narration_ref}' not found")


def _script_to_markdown(script: Script) -> str:
    """Convert Script to human-readable markdown."""
    lines = []
    for sec in script.sections:
        lines.append(f"## {sec.title}")
        lines.append("")
        for n in sec.narration:
            lines.append(f"- [{n.id}] {n.text}")
        lines.append("")
    return "\n".join(lines)
