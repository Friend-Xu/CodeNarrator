"""Render Manifest Builder — scene_plan/preset → 渲染计划（M4-01 + M4-02）。

确定性：无 LLM、无评分。Manifest 只声明"怎么渲染"，不复制 Artifact。

M4-02（C-042）Render Manifest Input Rule：manifest builder MUST
consume confirmed scene artifact；scene_plan-only 渲染仅允许 transient
preview——显式双模式：
  build_preview_manifest(): scene_plan-only（transient，不注册资产）
  build_confirmed_manifest(): 校验全部 step 已确认（scene_<step_id>
    资产存在），scene_refs 从资产取 scene_type + 版本锚点；manifest
    注册 ArtifactStore（generated_from 携带 scene 版本 → C-036 单跳 stale）

来源:
- chapter.theme 来自 scene_plan（compile 时经 preset_theme 派生写入）；
  缺失/未知时 fallback preset_theme(preset) → "gentleman"
- scene 级 visual_direction 来自 preset.visual_direction 快照
  （当前全局一致；结构保留 scene 级 = 为未来 scene 级覆盖留位）
- render_defaults 来自 preset.rendering_defaults
- narration_ref 格式 "script/<chapter_id>"（对应 script.json 的 section）

输出: <workspace>/renders/manifest.json（M4 渲染链路单一输入）。
"""

from __future__ import annotations

from pathlib import Path

from src.core.artifacts import ArtifactStore
from src.models.creative_preset import CreativePreset
from src.models.render_manifest import (ChapterRenderDeclaration,
                                        RenderManifest, SceneRenderRef,
                                        SourceContext)
from src.models.scene import ScenePlan
from src.modules.storyboard_compiler.compiler import preset_theme
from src.services.scene_handoff import PLAN_TYPE_TO_SCENEIR
from src.utils.file_io import read_json, write_json

FALLBACK_THEME = "gentleman"

MANIFEST_ARTIFACT = "render_manifest"


def build_preview_manifest(scene_plan_path: str, workspace_dir: str,
                           preset: CreativePreset | dict) -> str:
    """Transient preview：scene_plan-only 渲染计划（无 scene 确认）。

    仅用于预览；正式渲染必须走 build_confirmed_manifest（C-042）。
    """
    preset_obj = _coerce_preset(preset)
    scene = ScenePlan(**read_json(scene_plan_path))
    chapters = _declarations(scene, preset_obj, workspace_dir,
                             scene_types_from_plan=True)
    manifest = _assemble(scene, preset_obj, chapters)
    return _write_manifest(manifest, workspace_dir)


def build_confirmed_manifest(scene_plan_path: str, workspace_dir: str,
                             preset: CreativePreset | dict,
                             store: ArtifactStore | None = None) -> str:
    """Confirmed 渲染计划：MUST consume confirmed scene artifact（C-042）。

    - 每个 scene_plan step 必须有 scene_<step_id> 资产（propose_scene_from_plan
      + accept 后产生）；缺失 → ValueError（reject，列出缺失步骤）
    - scene_refs 从资产取 scene_type + scene_artifact_version（C-036 锚点）
    - timeline 必须存在（M4-04，A-016：Render 消费时间事实层）；缺失 →
      ValueError
    - manifest 注册 ArtifactStore（generated_from 携带 scene 版本 +
      timeline 版本）→ scene/timeline 变化时 render_manifest 单跳 stale
    """
    preset_obj = _coerce_preset(preset)
    scene = ScenePlan(**read_json(scene_plan_path))
    store = store or ArtifactStore(workspace_dir)

    missing = [s.step_id
               for ch in scene.chapters for s in ch.steps
               if store.read(f"scene_{s.step_id}") is None]
    if missing:
        raise ValueError("未确认的 scene（先 propose_scene_from_plan + "
                         f"accept_scene）: {sorted(missing)}")

    audio_map = _load_audio_map(workspace_dir)
    missing_audio = [ch.chapter_id for ch in scene.chapters
                     if ch.chapter_id not in audio_map]
    if missing_audio:
        raise ValueError("缺失音频（先 script audio 生成）："
                         f"{sorted(missing_audio)}")

    timeline_doc = store.read("timeline")
    if timeline_doc is None:
        raise ValueError("缺失 timeline（先 script timeline 组装）——"
                         "Render 的时间事实层未建立")

    chapters = _declarations(scene, preset_obj, workspace_dir,
                             scene_types_from_plan=False, store=store,
                             audio_map=audio_map)
    manifest = _assemble(scene, preset_obj, chapters)

    path = _write_manifest(manifest, workspace_dir)
    # C-036 锚点：manifest 依赖 confirmed scene 资产 + timeline
    # （版本边 → 单跳 stale：scene/timeline 变化 → manifest stale）
    edges = [{"artifact": f"scene_{sid}", "version": ver}
             for ch in chapters for ref in ch.scene_refs
             for sid, ver in [(ref.scene_id, ref.scene_artifact_version)]
             if ver is not None]
    edges.append({"artifact": "timeline", "version": timeline_doc["version"]})
    store.write(MANIFEST_ARTIFACT, manifest.model_dump(),
                generated_from=edges)
    return path


# ── 内部 ──────────────────────────────────────────────────────────────

def _declarations(scene: ScenePlan, preset_obj: CreativePreset,
                  workspace_dir: str, scene_types_from_plan: bool,
                  store: ArtifactStore | None = None,
                  audio_map: dict | None = None) -> list[dict]:
    chapter_titles = _load_chapter_titles(workspace_dir)
    audio_map = audio_map or {}
    chapters = []
    for ch in scene.chapters:
        theme = ch.theme or preset_theme(preset_obj.model_dump()) or FALLBACK_THEME
        scene_refs = []
        for s in ch.steps:
            if scene_types_from_plan:
                scene_type = PLAN_TYPE_TO_SCENEIR.get(s.type, "statement")
                version = None
            else:
                doc = store.read(f"scene_{s.step_id}")
                scene_type = doc["content"]["type"]
                version = doc["version"]
            scene_refs.append(SceneRenderRef(
                scene_id=s.step_id,
                scene_type=scene_type,
                visual_direction=preset_obj.visual_direction,
                scene_artifact_version=version))
        chapters.append(ChapterRenderDeclaration(
            chapter_id=ch.chapter_id,
            title=chapter_titles.get(ch.chapter_id, ""),
            theme=theme,
            narration_ref=f"script/{ch.chapter_id}",
            scene_refs=scene_refs,
            render_defaults=preset_obj.rendering_defaults,
            audio_ref=audio_map.get(ch.chapter_id),
        ))
    return chapters


def _load_audio_map(workspace_dir: str) -> dict:
    """audio_manifest artifact → {chapter_id: audio_artifact}（M4-03 接线）。

    读取 ArtifactStore 版本化清单（C-044 ④：audio_manifest 不再是
    audio/ 下裸文件）。
    """
    doc = ArtifactStore(workspace_dir).read("audio_manifest")
    if not doc:
        return {}
    return {c.get("chapter_id", ""): c.get("audio_artifact", "")
            for c in doc.get("content", {}).get("chapters", [])}


def _assemble(scene: ScenePlan, preset_obj: CreativePreset,
              chapters: list[ChapterRenderDeclaration]) -> RenderManifest:
    return RenderManifest(
        project_id=scene.scene_plan_id or "auto-generated",
        source_context=SourceContext(
            preset_id=preset_obj.preset_id,
            preset_version=preset_obj.preset_version,
        ),
        chapters=chapters,
    )


def _write_manifest(manifest: RenderManifest, workspace_dir: str) -> str:
    manifest_path = Path(workspace_dir) / "renders" / "manifest.json"
    write_json(str(manifest_path), manifest.model_dump())
    return str(manifest_path)


def _coerce_preset(preset: CreativePreset | dict) -> CreativePreset:
    if isinstance(preset, CreativePreset):
        return preset
    return CreativePreset.model_validate(preset)


def _load_chapter_titles(workspace_dir: str) -> dict:
    outline_path = Path(workspace_dir) / "planning" / "outline.json"
    if not outline_path.exists():
        return {}
    try:
        data = read_json(str(outline_path))
        return {ch.get("chapter_id", ""): ch.get("title", "")
                for ch in data.get("chapters", [])}
    except Exception:
        return {}
