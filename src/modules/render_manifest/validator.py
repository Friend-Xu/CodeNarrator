"""Render Manifest Validator — 渲染计划完整性校验（M4-01，C-041）。

确定性校验（无评分）：
- 结构：pydantic 解析失败 → ValueError（manifest 不可用）
- 引用：scene_id 必须存在于 scene_plan；narration_ref 必须对应
  script.json 的 section；theme 必须是渲染器可查的 THEMES 键
- 溯源：source_context 的 preset 必须可解析（registry，需 workspace_dir）

返回 findings 列表（空 = 通过）；严重结构错误 raise ValueError。
"""

from __future__ import annotations

from pathlib import Path

from src.models.render_manifest import RenderManifest
from src.utils.file_io import read_json

VALID_THEMES = frozenset()  # 延迟加载（避免 import 循环）


def _themes() -> frozenset:
    from src.modules.chapter_generator.generator import THEMES
    return frozenset(THEMES.keys())


def load_manifest(manifest_path: str) -> RenderManifest:
    """解析 manifest；结构不合法 → ValueError（渲染计划不可用）。"""
    try:
        data = read_json(manifest_path)
    except Exception as e:
        raise ValueError(f"manifest 不可读: {e}")
    try:
        return RenderManifest.model_validate(data)
    except Exception as e:
        raise ValueError(f"manifest 结构不合法: {e}")


def validate_manifest(manifest: RenderManifest, scene_plan_path: str,
                      workspace_dir: str | None = None) -> list[dict]:
    """校验 manifest 的引用完整性。返回 findings；空列表 = 通过。"""
    findings: list[dict] = []
    scene = read_json(scene_plan_path)

    plan_by_chapter = {ch["chapter_id"]: ch for ch in scene.get("chapters", [])}
    script_sections = _script_sections(workspace_dir)
    themes = _themes()

    for ch in manifest.chapters:
        cid = ch.chapter_id
        plan_ch = plan_by_chapter.get(cid)
        if plan_ch is None:
            findings.append({"rule": "chapter_ref", "chapter_id": cid,
                             "message": f"scene_plan 无章节 {cid}"})
            continue

        plan_step_ids = {s["step_id"] for s in plan_ch.get("steps", [])}
        manifest_step_ids = {r.scene_id for r in ch.scene_refs}
        if manifest_step_ids != plan_step_ids:
            missing = plan_step_ids - manifest_step_ids
            extra = manifest_step_ids - plan_step_ids
            findings.append({"rule": "scene_ref", "chapter_id": cid,
                             "message": f"scene_refs 与 scene_plan 不一致"
                                        f"（缺 {sorted(missing)}，多 {sorted(extra)}）"})

        if ch.theme not in themes:
            findings.append({"rule": "theme", "chapter_id": cid,
                             "message": f"未知 theme {ch.theme!r}"
                                        f"（可用: {sorted(themes)}）"})

        if ch.narration_ref != f"script/{cid}":
            findings.append({"rule": "narration_ref", "chapter_id": cid,
                             "message": f"narration_ref 应为 script/{cid}"
                                        f"，实际 {ch.narration_ref!r}"})
        elif cid not in script_sections:
            findings.append({"rule": "narration_ref", "chapter_id": cid,
                             "message": f"script.json 无 section {cid}"
                                        f"（narration_ref 悬空）"})

    if workspace_dir:
        from src.modules.preset_registry import PresetRegistry
        try:
            PresetRegistry(workspace_dir).get(
                manifest.source_context.preset_id,
                manifest.source_context.preset_version)
        except ValueError as e:
            findings.append({"rule": "source_context",
                             "message": str(e)})

    return findings


def _script_sections(workspace_dir: str | None) -> set[str]:
    if not workspace_dir:
        return set()
    script_path = Path(workspace_dir) / "planning" / "script.json"
    if not script_path.exists():
        return set()
    try:
        data = read_json(str(script_path))
        return {s.get("section_id", "") for s in data.get("sections", [])}
    except Exception:
        return set()
