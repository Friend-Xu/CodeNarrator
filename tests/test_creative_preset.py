"""creative_preset.py 契约测试 — CreativePreset Schema v0.2 硬校验（C-039/C-043）。"""

import pytest
from pydantic import ValidationError

from src.models.creative_preset import (CreativePreset, PresetSource,
                                        SCHEMA_VERSION)


def _valid(**overrides):
    data = {
        "preset_id": "my_style",
        "preset_version": 1,
        "source": "workspace",
        "created_from": {"preset_id": "technical_explainer", "preset_version": 1},
        "display": {"name": "我的风格"},
        "narrative_direction": {
            "audience_level": "beginner", "tone": "warm", "pacing": "medium",
            "hook_strategy": "story_first", "information_density": "medium",
            "sentence_style": "short", "analogy": True, "example_frequency": "medium",
        },
        "visual_direction": {
            "color_system": "dark", "typography": "serif", "layout": "fullscreen",
            "motion_language": "static", "illustration_style": "abstract",
        },
        "rendering_defaults": {
            "subtitle_style": "bottom", "transition_style": "fade", "bgm_direction": "ambient",
        },
        "voice_direction": {
            "style": "warm", "speed": "medium", "emotion": "neutral",
        },
    }
    data.update(overrides)
    return data


def test_valid_workspace_preset_parses():
    p = CreativePreset.model_validate(_valid())
    assert p.schema_version == SCHEMA_VERSION
    assert p.source == PresetSource.WORKSPACE
    assert p.created_from.preset_id == "technical_explainer"
    assert p.narrative_direction.tone.value == "warm"


def test_schema_version_defaults():
    assert CreativePreset.model_validate(_valid()).schema_version == "0.2"


def test_builtin_with_created_from_rejected():
    with pytest.raises(ValidationError):
        CreativePreset.model_validate(_valid(source="builtin"))


def test_builtin_without_created_from_ok():
    p = CreativePreset.model_validate(_valid(source="builtin", created_from=None))
    assert p.source == PresetSource.BUILTIN


def test_illegal_enum_rejected():
    """扩风格走 schema 版本升级——非法枚举值直接拒绝，不自由文本。"""
    with pytest.raises(ValidationError):
        CreativePreset.model_validate(_valid(
            **{"narrative_direction": {
                "audience_level": "beginner", "tone": "whatever",
                "pacing": "medium", "hook_strategy": "story_first",
                "information_density": "medium", "sentence_style": "short",
                "analogy": True, "example_frequency": "medium",
            }}))


def test_illegal_hook_strategy_rejected():
    with pytest.raises(ValidationError):
        CreativePreset.model_validate(_valid(
            **{"narrative_direction": {
                "audience_level": "beginner", "tone": "warm", "pacing": "medium",
                "hook_strategy": "bilibili_up主风", "information_density": "medium",
                "sentence_style": "short", "analogy": True, "example_frequency": "medium",
            }}))


def test_extra_field_rejected():
    """extra=forbid：未知字段（如未来视觉字段）在 v0.1 直接拒绝。"""
    with pytest.raises(ValidationError):
        CreativePreset.model_validate(_valid(**{"visual_direction": {
            "color_system": "dark", "typography": "serif", "layout": "fullscreen",
            "motion_language": "static", "illustration_style": "abstract",
            "character_animation": "on",
        }}))


def test_top_level_extra_rejected():
    with pytest.raises(ValidationError):
        CreativePreset.model_validate(_valid(extra_field=1))


def test_required_fields_enforced():
    data = _valid()
    del data["rendering_defaults"]
    with pytest.raises(ValidationError):
        CreativePreset.model_validate(data)


def test_preset_id_format():
    with pytest.raises(ValidationError):
        CreativePreset.model_validate(_valid(preset_id="My Style!"))
