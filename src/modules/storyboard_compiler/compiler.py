"""Storyboard Compiler — ProjectIR → scene_plan.json + script.json

Pure function, no LLM call. Converts NarrativeNode[] into the existing
ScenePlan format so downstream stages (chapter_generator, audio, render)
work without modification.
"""

from __future__ import annotations

from pathlib import Path

from src.models.narrative_ir import ProjectIR
from src.utils.file_io import read_json, write_json


def compile_project(project_ir_path: str, workspace_dir: str, theme: str = "gentleman") -> str:
    """Read project_ir.json, write scene_plan.json + script.json.

    Returns path to scene_plan.json (for backward compatibility).
    """
    data = read_json(project_ir_path)
    ir = ProjectIR(**data)

    workspace = Path(workspace_dir)

    scene_plan = _build_scene_plan(ir, theme=theme)
    scenes_dir = workspace / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)
    scene_path = scenes_dir / "scene_plan.json"
    write_json(str(scene_path), scene_plan)

    script = _build_script(ir)
    planning_dir = workspace / "planning"
    planning_dir.mkdir(parents=True, exist_ok=True)
    script_path = planning_dir / "script.json"
    write_json(str(script_path), script)

    outline = _build_outline(ir)
    outline_path = planning_dir / "outline.json"
    write_json(str(outline_path), outline)

    total_steps = sum(len(ch["steps"]) for ch in scene_plan["chapters"])
    print(f"  Compiled: {len(ir.chapters)} chapters -> {total_steps} scene steps")
    return str(scene_path)


def _build_scene_plan(ir: ProjectIR, theme: str = "gentleman") -> dict:
    chapters_out = []
    for ch in ir.chapters:
        steps = []
        step_idx = 0
        for node in ch.nodes:
            step_idx += 1
            steps.append({
                "step_id": f"{ch.id}_s{step_idx:02d}",
                "type": "text",
                "title": node.purpose or node.narration_text[:60],
                "narration_ref": node.id,
            })

            if node.narration_text.strip():
                step_idx += 1
                steps.append({
                    "step_id": f"{ch.id}_s{step_idx:02d}",
                    "type": "text",
                    "title": node.narration_text[:120],
                    "narration_ref": node.id,
                })

            if node.hook.strip():
                step_idx += 1
                title = f"Hook: {node.hook[:80]}"
                if node.payoff.strip():
                    title += f" -> {node.payoff[:60]}"
                steps.append({
                    "step_id": f"{ch.id}_s{step_idx:02d}",
                    "type": "text",
                    "title": title,
                    "narration_ref": node.id,
                })

            if node.shot_plan.strip():
                step_idx += 1
                steps.append({
                    "step_id": f"{ch.id}_s{step_idx:02d}",
                    "type": "diagram",
                    "title": f"[{node.visual_goal or 'shot'}] {node.shot_plan[:100]}",
                    "narration_ref": node.id,
                })

            # Digestion step after key insight nodes (has hook + substantial narration)
            if node.hook.strip() and len(node.narration_text) > 80:
                step_idx += 1
                steps.append({
                    "step_id": f"{ch.id}_s{step_idx:02d}",
                    "type": "pause",
                    "title": "(消化)",
                    "narration_ref": node.id,
                })

        # Insert text transitions to break up 3+ consecutive rich visual steps
        steps = _insert_transitions(steps, ch.id)

        chapters_out.append({
            "chapter_id": ch.id,
            "theme": theme,
            "steps": steps,
        })

    return {
        "scene_plan_id": ir.title or "auto-generated",
        "chapters": chapters_out,
    }


def _insert_transitions(steps: list, chapter_id: str) -> list:
    """Insert a text-type transition step between 3+ consecutive diagram/code steps."""
    rich_types = {"diagram", "code", "animation", "screenshot_needed"}
    result = []
    rich_run = 0

    for s in steps:
        result.append(s)
        if s.get("type") in rich_types:
            rich_run += 1
        else:
            rich_run = 0
        if rich_run == 3:
            transition = {
                "step_id": "",
                "type": "text",
                "title": "(过渡)",
                "narration_ref": s.get("narration_ref", ""),
                "_transition": True,
            }
            result.append(transition)
            rich_run = 0

    # Renumber
    for i, s in enumerate(result):
        s["step_id"] = f"{chapter_id}_s{i + 1:02d}"

    return result


def _build_script(ir: ProjectIR) -> dict:
    sections = []
    for ch in ir.chapters:
        items = []
        for node in ch.nodes:
            items.append({
                "id": node.id,
                "text": node.narration_text,
                "target_seconds": int(node.duration_sec),
            })
        sections.append({
            "section_id": ch.id,
            "title": ch.title,
            "narration": items,
        })

    return {
        "script_id": ir.title or "auto-generated",
        "language": "zh-CN",
        "sections": sections,
    }


def _build_outline(ir: ProjectIR) -> dict:
    chapters_out = []
    for ch in ir.chapters:
        steps = []
        info_pool = []
        for node in ch.nodes:
            steps.append({
                "step_id": node.id,
                "title": node.purpose or node.narration_text[:60],
            })
            if node.purpose.strip():
                info_pool.append(node.purpose.strip())
            if node.visual_goal.strip():
                info_pool.append(node.visual_goal.strip())
        chapters_out.append({
            "chapter_id": ch.id,
            "title": ch.title,
            "steps": steps,
            "info_pool": info_pool[:10],
        })

    return {
        "outline_id": ir.title or "auto-generated",
        "chapters": chapters_out,
    }
