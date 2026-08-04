"""Storyboard Compiler — ProjectIR → scene_plan.json + script.json

Pure function, no LLM call. Converts NarrativeNode[] into the existing
ScenePlan format so downstream stages (chapter_generator, audio, render)
work without modification.
"""

from __future__ import annotations

from pathlib import Path

from src.models.narrative_ir import ProjectIR
from src.utils.file_io import read_json, write_json

# Theme adapter（A-010 Phase 2.2，C-039 消费映射）:
# preset.visual_direction(layout + motion) → 章节 theme（确定性映射）。
# 迁移路径: preset → adapter → theme → compiler；等 preset 稳定后废弃 theme 参数。
_THEME_BY_LAYOUT_MOTION = {
    ("split", "static"): "gentleman",
    ("split", "subtle"): "gentleman",
    ("split", "dynamic"): "light-minimal",
    ("fullscreen", "static"): "dark-tech",
    ("fullscreen", "subtle"): "dark-tech",
    ("fullscreen", "dynamic"): "corporate",
    ("card", "static"): "academic",
    ("card", "subtle"): "academic",
    ("card", "dynamic"): "apple-minimal",
}


def preset_theme(preset: dict | None) -> str | None:
    """preset → 章节 theme；preset 缺失/无 visual_direction → None（调用方保持默认）。"""
    if not preset:
        return None
    v = preset.get("visual_direction") or {}
    return _THEME_BY_LAYOUT_MOTION.get((v.get("layout"), v.get("motion_language")))


def compile_project(project_ir_path: str, workspace_dir: str, theme: str = "gentleman",
                    generation_context: dict | None = None,
                    preset: dict | None = None) -> str:
    """Read project_ir.json, write scene_plan.json + script.json + outline.json.

    generation_context: Runner 创建（A-010 Phase 1）——沿链传递，嵌入三个
    输出的 metadata.generation_context（生成输入快照，非 Artifact 内容）。
    preset: 创作方向预设快照（A-010 Phase 2.2）——visual_direction
    (layout + motion) 经 theme adapter 派生章节 theme（preset 优先于 theme 参数）。

    Returns path to scene_plan.json (for backward compatibility).
    """
    data = read_json(project_ir_path)
    ir = ProjectIR(**data)

    workspace = Path(workspace_dir)
    meta = {"generation_context": generation_context} if generation_context else {}

    derived = preset_theme(preset)
    if derived:
        theme = derived
    scene_plan = _build_scene_plan(ir, theme=theme)
    if meta:
        scene_plan["metadata"] = meta
    scenes_dir = workspace / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)
    scene_path = scenes_dir / "scene_plan.json"
    write_json(str(scene_path), scene_plan)

    script = _build_script(ir)
    if meta:
        script["metadata"] = meta
    planning_dir = workspace / "planning"
    planning_dir.mkdir(parents=True, exist_ok=True)
    script_path = planning_dir / "script.json"
    write_json(str(script_path), script)

    outline = _build_outline(ir)
    if meta:
        outline["metadata"] = meta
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
