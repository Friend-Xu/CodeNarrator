"""RenderManifest 契约测试 — M4-01（C-041）：渲染计划 schema 冻结。"""

import pytest
from pydantic import ValidationError

from src.models.render_manifest import (ChapterRenderDeclaration,
                                        RenderManifest, SceneRenderRef,
                                        SourceContext)


def _manifest(**overrides) -> dict:
    data = {
        "manifest_version": "1.0",
        "project_id": "权限模式",
        "source_context": {"preset_id": "technical_explainer",
                           "preset_version": 1},
        "chapters": [{
            "chapter_id": "ch_01",
            "title": "权限模式",
            "theme": "gentleman",
            "narration_ref": "script/ch_01",
            "scene_refs": [{
                "scene_id": "ch_01_s01",
                "scene_type": "flow",
                "visual_direction": {
                    "color_system": "light", "typography": "mono",
                    "layout": "split", "motion_language": "subtle",
                    "illustration_style": "diagram",
                },
            }],
            "render_defaults": {
                "subtitle_style": "bottom", "transition_style": "fade",
                "bgm_direction": "none",
            },
        }],
    }
    data.update(overrides)
    return data


def test_manifest_roundtrip():
    m = RenderManifest.model_validate(_manifest())
    assert m.manifest_version == "1.0"
    assert m.source_context.preset_id == "technical_explainer"
    assert m.source_context.preset_version == 1
    ch = m.chapters[0]
    assert ch.chapter_id == "ch_01" and ch.theme == "gentleman"
    assert ch.narration_ref == "script/ch_01"
    ref = ch.scene_refs[0]
    assert ref.scene_id == "ch_01_s01"
    assert ref.scene_type == "flow"
    assert ref.visual_direction.typography == "mono"
    assert ref.visual_direction.illustration_style == "diagram"
    assert ref.scene_artifact_version is None  # preview 模式无版本锚点
    assert ch.render_defaults.transition_style == "fade"


def test_manifest_scene_artifact_version():
    m = RenderManifest.model_validate(_manifest())
    ch = m.chapters[0]
    ch.scene_refs[0].scene_artifact_version = 2
    m2 = RenderManifest.model_validate(m.model_dump())
    assert m2.chapters[0].scene_refs[0].scene_artifact_version == 2


def test_manifest_audio_ref_default_none():
    m = RenderManifest.model_validate(_manifest())
    assert m.chapters[0].audio_ref is None  # preview 无音频接线


def test_manifest_audio_ref_settable():
    data = _manifest()
    data["chapters"][0]["audio_ref"] = "audio/artifacts/chapter_ch_01.mp3"
    m = RenderManifest.model_validate(data)
    assert m.chapters[0].audio_ref == "audio/artifacts/chapter_ch_01.mp3"
    # narration_ref 保持 script 来源（C-043：不覆盖）
    assert m.chapters[0].narration_ref == "script/ch_01"


def test_manifest_rejects_missing_scene_type():
    data = _manifest()
    del data["chapters"][0]["scene_refs"][0]["scene_type"]
    with pytest.raises(ValidationError):
        RenderManifest.model_validate(data)


def test_manifest_rejects_unknown_field():
    data = _manifest(extra_field="x")
    with pytest.raises(ValidationError):
        RenderManifest.model_validate(data)


def test_manifest_rejects_unknown_scene_field():
    data = _manifest()
    data["chapters"][0]["scene_refs"][0]["visual_direction"]["style"] = "x"
    with pytest.raises(ValidationError):
        RenderManifest.model_validate(data)


def test_manifest_requires_source_context():
    data = _manifest()
    del data["source_context"]
    with pytest.raises(ValidationError):
        RenderManifest.model_validate(data)


def test_manifest_requires_scene_refs_nonempty():
    data = _manifest()
    data["chapters"][0]["scene_refs"] = []
    with pytest.raises(ValidationError):
        RenderManifest.model_validate(data)


def test_manifest_requires_chapters_nonempty():
    data = _manifest(chapters=[])
    with pytest.raises(ValidationError):
        RenderManifest.model_validate(data)


def test_manifest_rejects_bad_preset_id():
    data = _manifest()
    data["source_context"]["preset_id"] = "Technical-Explainer"
    with pytest.raises(ValidationError):
        RenderManifest.model_validate(data)


def test_manifest_rejects_bad_theme_empty():
    data = _manifest()
    data["chapters"][0]["theme"] = ""
    with pytest.raises(ValidationError):
        RenderManifest.model_validate(data)


def test_manifest_version_fixed():
    data = _manifest(manifest_version="2.0")
    with pytest.raises(ValidationError):
        RenderManifest.model_validate(data)


def test_scene_ref_requires_visual_direction():
    data = _manifest()
    del data["chapters"][0]["scene_refs"][0]["visual_direction"]
    with pytest.raises(ValidationError):
        RenderManifest.model_validate(data)
