"""storyboard_compiler theme adapter 测试（A-010 Phase 2.2）。

preset.visual_direction(layout + motion) → 章节 theme 的确定性映射；
preset 优先于 theme 参数；theme 参数保留不删（迁移路径）。
"""

import json

from src.models.creative_preset import CreativePreset
from src.modules.preset_registry import BUILTIN_PRESETS
from src.modules.storyboard_compiler.compiler import compile_project, preset_theme

_THEMES = {"gentleman", "light-minimal", "dark-tech", "corporate",
           "academic", "apple-minimal"}


def _preset_dict(layout="split", motion="subtle", **kw) -> dict:
    data = {
        "preset_id": "t", "preset_version": 1, "source": "workspace",
        "display": {"name": "t"},
        "narrative_direction": {
            "audience_level": "beginner", "tone": "clear", "pacing": "medium",
            "hook_strategy": "problem_first", "information_density": "medium",
            "sentence_style": "short", "analogy": True, "example_frequency": "medium",
        },
        "visual_direction": {
            "color_system": "light", "typography": "system", "layout": layout,
            "motion_language": motion, "illustration_style": "diagram",
        },
        "rendering_defaults": {
            "subtitle_style": "bottom", "transition_style": "fade",
            "bgm_direction": "none",
        },
        "voice_direction": {
            "style": "warm", "speed": "medium", "emotion": "neutral",
        },
    }
    data.update(kw)
    return CreativePreset.model_validate(data).model_dump()


class TestPresetTheme:
    def test_all_nine_combos_covered(self):
        for layout in ("split", "fullscreen", "card"):
            for motion in ("static", "subtle", "dynamic"):
                assert preset_theme(_preset_dict(layout, motion)) in _THEMES

    def test_split_subtle_gentleman(self):
        assert preset_theme(_preset_dict("split", "subtle")) == "gentleman"

    def test_fullscreen_static_dark_tech(self):
        assert preset_theme(_preset_dict("fullscreen", "static")) == "dark-tech"

    def test_card_dynamic_apple_minimal(self):
        assert preset_theme(_preset_dict("card", "dynamic")) == "apple-minimal"

    def test_none_preset_returns_none(self):
        assert preset_theme(None) is None
        assert preset_theme({}) is None

    def test_builtin_presets_map_to_expected_themes(self):
        themes = {p.preset_id: preset_theme(p.model_dump()) for p in BUILTIN_PRESETS}
        assert themes == {"technical_explainer": "gentleman",
                          "documentary_story": "dark-tech",
                          "casual_creator": "apple-minimal"}


def _make_ir(tmp_path) -> str:
    ir = {"title": "t", "source_path": "x", "content_type": "general",
          "target_audience": "", "chapters": [
              {"id": "ch_01", "title": "c", "nodes": [
                  {"id": "n_001", "chapter_id": "ch_01", "purpose": "p",
                   "narration_text": "x", "duration_sec": 8.0}]}],
          "metadata": {}}
    p = tmp_path / "planning" / "project_ir.json"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps(ir, ensure_ascii=False), encoding="utf-8")
    return str(p)


def _chapter_theme(tmp_path) -> str:
    plan = json.loads((tmp_path / "scenes" / "scene_plan.json")
                      .read_text(encoding="utf-8"))
    return plan["chapters"][0]["theme"]


class TestCompileWithPreset:
    def test_theme_derived_from_preset(self, tmp_path):
        compile_project(_make_ir(tmp_path), str(tmp_path),
                        preset=_preset_dict("fullscreen", "static"))
        assert _chapter_theme(tmp_path) == "dark-tech"

    def test_no_preset_keeps_theme_param(self, tmp_path):
        compile_project(_make_ir(tmp_path), str(tmp_path))
        assert _chapter_theme(tmp_path) == "gentleman"

    def test_preset_overrides_theme_param(self, tmp_path):
        """preset 优先于 theme 参数（迁移路径：adapter → theme → compiler）。"""
        compile_project(_make_ir(tmp_path), str(tmp_path), theme="academic",
                        preset=_preset_dict("split", "subtle"))
        assert _chapter_theme(tmp_path) == "gentleman"

    def test_generation_context_still_embedded(self, tmp_path):
        compile_project(_make_ir(tmp_path), str(tmp_path),
                        preset=_preset_dict("card", "dynamic"),
                        generation_context={"preset": {"id": "t", "version": 1},
                                            "source": "workspace",
                                            "default_preset": False})
        plan = json.loads((tmp_path / "scenes" / "scene_plan.json")
                          .read_text(encoding="utf-8"))
        assert plan["metadata"]["generation_context"]["preset"] == \
            {"id": "t", "version": 1}
