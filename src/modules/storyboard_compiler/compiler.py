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
    from src.utils.instruction_guard import looks_like_instruction

    chapters_out = []
    for ch in ir.chapters:
        steps = []
        step_idx = 0
        for node in ch.nodes:
            step_idx += 1
            # 合并 purpose + narration + hook 为一个主步
            title = node.purpose or node.narration_text[:60]
            if looks_like_instruction(title):
                title = node.narration_text[:60] or node.id
            primary = {
                "step_id": f"{ch.id}_s{step_idx:02d}",
                "type": _infer_device_type(node),
                "title": title,
                "narration_ref": node.id,
            }
            if node.hook.strip():
                primary["hook"] = node.hook.strip()
            if node.payoff.strip():
                primary["payoff"] = node.payoff.strip()
            if node.visual_goal.strip():
                primary["visual_goal"] = node.visual_goal.strip()
            steps.append(primary)

        chapters_out.append({
            "chapter_id": ch.id,
            "theme": theme,
            "steps": steps,
        })

    return {
        "scene_plan_id": ir.title or "auto-generated",
        "chapters": chapters_out,
    }


def _infer_device_type(node) -> str:
    """根据节点内容推断最佳视觉设备类型。"""
    text = (node.narration_text + " " + node.purpose).lower()
    code_kw = ["代码", "code", "配置", "config", "命令", "cli", "api", "语法", "参数"]
    diagram_kw = ["流程", "架构", "结构", "步骤", "模式", "flow", "图"]

    if any(kw in text for kw in code_kw):
        return "code"
    if any(kw in text for kw in diagram_kw):
        return "diagram"
    return "text"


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
