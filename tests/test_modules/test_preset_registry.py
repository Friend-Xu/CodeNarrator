"""PresetRegistry 单测 — builtin 解析 / workspace 快照存取（A-010 §2）。"""

import pytest
from pydantic import ValidationError

from src.models.creative_preset import CreativePreset, PresetSource
from src.modules.preset_registry import (BUILTIN_PRESETS, DEFAULT_PRESET_ID,
                                         PresetRegistry, render_direction)


def _ws_preset(version=1, preset_id="my_style", **kw):
    data = {
        "preset_id": preset_id,
        "preset_version": version,
        "source": "workspace",
        "created_from": {"preset_id": "technical_explainer", "preset_version": 1},
        "display": {"name": "我的风格"},
        "narrative_direction": {
            "audience_level": "beginner", "tone": "warm", "pacing": "fast",
            "hook_strategy": "story_first", "information_density": "high",
            "sentence_style": "short", "analogy": True, "example_frequency": "high",
        },
        "visual_direction": {
            "color_system": "dark", "typography": "serif", "layout": "card",
            "motion_language": "dynamic", "illustration_style": "flow",
        },
        "rendering_defaults": {
            "subtitle_style": "bottom", "transition_style": "slide",
            "bgm_direction": "energetic",
        },
        "voice_direction": {
            "style": "warm", "speed": "fast", "emotion": "excited",
        },
    }
    data.update(kw)
    return CreativePreset.model_validate(data)


class TestGet:
    def test_builtin_by_id(self):
        p = PresetRegistry().get("technical_explainer")
        assert p.preset_id == "technical_explainer"
        assert p.source == PresetSource.BUILTIN

    def test_get_latest_when_multiple_versions(self, tmp_path):
        r = PresetRegistry(str(tmp_path))
        r.save_workspace_preset(_ws_preset(version=1))
        r.save_workspace_preset(_ws_preset(version=2))
        assert r.get("my_style").preset_version == 2  # 缺 version → 最新版

    def test_get_specific_version(self, tmp_path):
        r = PresetRegistry(str(tmp_path))
        r.save_workspace_preset(_ws_preset(version=1))
        r.save_workspace_preset(_ws_preset(version=2))
        assert r.get("my_style", version=1).preset_version == 1

    def test_unknown_id_raises(self):
        with pytest.raises(ValueError, match="未知预设"):
            PresetRegistry().get("no_such_preset")

    def test_unknown_version_raises(self):
        with pytest.raises(ValueError, match="无版本"):
            PresetRegistry().get("technical_explainer", version=99)


class TestList:
    def test_three_builtins(self):
        ids = {p.preset_id for p in PresetRegistry().list_available()}
        assert ids == {"technical_explainer", "documentary_story", "casual_creator"}

    def test_default_is_technical_explainer(self):
        assert DEFAULT_PRESET_ID == "technical_explainer"

    def test_builtin_no_created_from(self):
        for p in BUILTIN_PRESETS:
            assert p.created_from is None


class TestSave:
    def test_save_and_reload(self, tmp_path):
        r = PresetRegistry(str(tmp_path))
        r.save_workspace_preset(_ws_preset())
        assert (tmp_path / "presets" / "my_style_v1.json").exists()

        r2 = PresetRegistry(str(tmp_path))
        p = r2.get("my_style")
        assert p.preset_id == "my_style" and p.source == PresetSource.WORKSPACE
        assert p.created_from.preset_id == "technical_explainer"  # 来源可追溯
        assert p.narrative_direction.pacing.value == "fast"

    def test_save_same_version_refused(self, tmp_path):
        r = PresetRegistry(str(tmp_path))
        r.save_workspace_preset(_ws_preset(version=1))
        with pytest.raises(ValueError, match="已存在"):
            r.save_workspace_preset(_ws_preset(version=1))

    def test_save_builtin_refused(self, tmp_path):
        r = PresetRegistry(str(tmp_path))
        with pytest.raises(ValueError, match="只接受 source=workspace"):
            r.save_workspace_preset(BUILTIN_PRESETS[0])

    def test_save_without_workspace_dir_refused(self):
        r = PresetRegistry()
        with pytest.raises(ValueError, match="未配置 workspace_dir"):
            r.save_workspace_preset(_ws_preset())

    def test_workspace_override_builtin(self, tmp_path):
        """workspace 同 id 同版本 → 用户覆盖系统默认（get 解析用户快照）。"""
        r = PresetRegistry(str(tmp_path))
        r.save_workspace_preset(_ws_preset(preset_id="technical_explainer", version=1))
        p = r.get("technical_explainer")
        assert p.source == PresetSource.WORKSPACE
        assert p.display.name == "我的风格"

    def test_save_rejects_unknown_schema_version(self, tmp_path):
        r = PresetRegistry(str(tmp_path))
        with pytest.raises(ValueError, match="schema_version"):
            r.save_workspace_preset(_ws_preset(**{"schema_version": "9.9"}))

    def test_corrupt_snapshot_skipped(self, tmp_path):
        (tmp_path / "presets").mkdir()
        (tmp_path / "presets" / "broken_v1.json").write_text("{not json", encoding="utf-8")
        assert PresetRegistry(str(tmp_path)).get("technical_explainer").source \
            == PresetSource.BUILTIN  # 损坏快照不阻断其他 preset


class TestPromptBlock:
    def test_splitter_block_has_all_dims(self):
        p = _ws_preset()
        block = render_direction(p.model_dump(), "splitter")
        assert "创作方向" in block and "受众水平" in block and "示例频率" in block
        assert "初学者" in block and "故事开场" not in block  # hook 字段不进 splitter

    def test_hook_block_has_strategy(self):
        p = _ws_preset()
        block = render_direction(p.model_dump(), "hook")
        assert "钩子策略" in block and "故事开场" in block

    def test_shot_block_has_layout_motion(self):
        p = _ws_preset()
        block = render_direction(p.model_dump(), "shot")
        assert "画面风格" in block and "构图倾向" in block and "卡片式" in block
        assert "受众水平" not in block  # narrative 字段不进 shot

    def test_empty_preset_placeholder(self):
        assert "未指定预设" in render_direction({}, "splitter")

    def test_enrich_block_has_color_illustration_typography(self):
        p = _ws_preset()  # visual: dark/serif/card/dynamic/flow
        block = render_direction(p.model_dump(), "enrich")
        assert "视觉方向" in block and "配色系统" in block and "深色（深底、浅色文字）" in block
        assert "衬线（书卷感）" in block and "流程图优先" in block
        assert "受众水平" not in block  # narrative 字段不进 enrich

    def test_unknown_scope_raises(self):
        with pytest.raises(ValueError, match="未知消费方"):
            render_direction({}, "render")
