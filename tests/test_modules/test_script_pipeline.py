"""ScriptPipelineRunner 验收测试 — A-010 Phase 1。

A-010-1: 指定 preset（documentary_story@1）→ script.json 含
         generation_context.preset.version=1
A-010-2: 不指定 → default_preset=true
A-010-3: 非法（xxx@9）→ reject，不 fallback
附加: generation_context 沿四产物传播 / 唯一解析点 / parse_preset_ref。
"""

import json

import pytest

from src.models.creative_preset import CreativePreset
from src.modules.preset_registry import PresetRegistry
from src.modules.script_pipeline import (ScriptPipelineRunner, parse_preset_ref)


class RecordingProvider:
    def __init__(self, responses):
        self.responses = list(responses)
        self.prompts = []

    def chat(self, *, messages, system, max_tokens):
        self.prompts.append(messages[0]["content"])
        return self.responses.pop(0)


_SPLIT = json.dumps({
    "title": "测试", "chapters": [{"id": "ch_01", "title": "章节一", "nodes": [
        {"id": "n_001", "chapter_id": "ch_01", "purpose": "权限模式概述",
         "narration_text": "六种模式控制 Agent 访问。", "duration_sec": 8}]}]},
    ensure_ascii=False)
_HOOK = json.dumps({"hooks": [{"node_id": "n_001", "hook": "你知道有几种吗？",
                               "payoff": "六种。", "hook_resolved_at": "n_002"}]},
                   ensure_ascii=False)
_SHOT = json.dumps({"shots": []}, ensure_ascii=False)


def _patch_provider(monkeypatch):
    rec = RecordingProvider([_SPLIT, _HOOK, _SHOT])
    monkeypatch.setattr("src.modules.axis_planner.planner.create_planning_provider",
                        lambda: rec)
    return rec


def _run(monkeypatch, tmp_path, preset_ref=None):
    _patch_provider(monkeypatch)
    src = tmp_path / "in.md"
    src.write_text("# 权限模式\n\n六种模式控制 Agent 访问。", encoding="utf-8")
    return ScriptPipelineRunner(str(tmp_path)).run(str(src), preset_ref=preset_ref)


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_a010_1_specified_preset_lands_in_script(monkeypatch, tmp_path):
    """--preset documentary_story@1 → script.json generation_context.preset.version=1。"""
    result = _run(monkeypatch, tmp_path, preset_ref="documentary_story@1")
    script = _read_json(tmp_path / "planning" / "script.json")
    gc = script["metadata"]["generation_context"]
    assert gc["preset"] == {"id": "documentary_story", "version": 1}
    assert gc["default_preset"] is False
    assert result.preset.preset_id == "documentary_story"


def test_a010_2_default_preset_flag(monkeypatch, tmp_path):
    """不指定 → 默认 technical_explainer + default_preset=true（C-030 system_default）。"""
    result = _run(monkeypatch, tmp_path)
    script = _read_json(tmp_path / "planning" / "script.json")
    gc = script["metadata"]["generation_context"]
    assert gc["preset"] == {"id": "technical_explainer", "version": 1}
    assert gc["source"] == "builtin"
    assert gc["default_preset"] is True
    assert result.default_preset is True


def test_a010_3_unknown_preset_rejected_no_fallback(monkeypatch, tmp_path):
    """--preset xxx@9 → reject；不产生产物（不可追溯生成禁止）。"""
    with pytest.raises(ValueError, match="未知预设"):
        _run(monkeypatch, tmp_path, preset_ref="xxx@9")
    assert not (tmp_path / "planning" / "script.json").exists()


def test_generation_context_propagates_all_artifacts(monkeypatch, tmp_path):
    """generation_context 沿 project_ir / scene_plan / script / outline 传播。"""
    _run(monkeypatch, tmp_path, preset_ref="casual_creator")
    for rel in ["planning/project_ir.json", "scenes/scene_plan.json",
                "planning/script.json", "planning/outline.json"]:
        doc = _read_json(tmp_path / rel)
        assert doc["metadata"]["generation_context"]["preset"] == \
            {"id": "casual_creator", "version": 1}, rel


def test_workspace_preset_resolved_by_id(monkeypatch, tmp_path):
    """workspace 快照按 id 解析（Runner 唯一解析点，registry 持有）。"""
    ws = tmp_path / "ws"
    ws.mkdir()
    registry = PresetRegistry(str(ws))
    registry.save_workspace_preset(CreativePreset.model_validate({
        "preset_id": "my_style", "preset_version": 1, "source": "workspace",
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
            "style": "warm", "speed": "medium", "emotion": "neutral",
        },
    }))
    src = tmp_path / "in.md"
    src.write_text("# 主题\n\n正文。", encoding="utf-8")
    monkeypatch.setattr("src.modules.axis_planner.planner.create_planning_provider",
                        lambda: RecordingProvider([_SPLIT, _HOOK, _SHOT]))
    result = ScriptPipelineRunner(str(ws), registry=registry).run(
        str(src), preset_ref="my_style")
    assert result.preset.source.value == "workspace"
    assert result.default_preset is False


def test_explicit_preset_object_used_directly(monkeypatch, tmp_path):
    p = PresetRegistry().get("documentary_story")
    result = _run(monkeypatch, tmp_path, preset_ref=p)
    assert result.preset.preset_id == "documentary_story"
    assert result.default_preset is False


def test_scene_plan_theme_derived_from_preset(monkeypatch, tmp_path):
    """Phase 2.2：preset → theme adapter → scene_plan 章节主题（documentary → dark-tech）。"""
    _run(monkeypatch, tmp_path, preset_ref="documentary_story@1")
    plan = _read_json(tmp_path / "scenes" / "scene_plan.json")
    assert plan["chapters"][0]["theme"] == "dark-tech"


def test_consistency_findings_recorded(monkeypatch, tmp_path):
    """Phase 3：documentary（story_first）配 question 型钩子 → 冲突 finding 落盘。"""
    result = _run(monkeypatch, tmp_path, preset_ref="documentary_story@1")
    assert any(f["rule"] == "hook_opening" and "类型不符" in f["message"]
               for f in result.consistency)
    ir = _read_json(tmp_path / "planning" / "project_ir.json")
    assert ir["metadata"]["consistency"] == result.consistency


def test_consistency_clean_for_matching_preset(monkeypatch, tmp_path):
    """casual_creator（question_first）+ 问号钩子 → 无冲突。"""
    result = _run(monkeypatch, tmp_path, preset_ref="casual_creator@1")
    assert result.consistency == []


class TestParsePresetRef:
    def test_id_with_version(self):
        assert parse_preset_ref("documentary_story@1") == ("documentary_story", 1)

    def test_id_only(self):
        assert parse_preset_ref("casual_creator") == ("casual_creator", None)

    def test_whitespace_stripped(self):
        assert parse_preset_ref("  a@2  ") == ("a", 2)

    def test_empty_rejected(self):
        with pytest.raises(ValueError):
            parse_preset_ref("")

    def test_bad_version_rejected(self):
        with pytest.raises(ValueError, match="非法 preset 引用"):
            parse_preset_ref("a@x")

    def test_empty_id_rejected(self):
        with pytest.raises(ValueError, match="非法 preset 引用"):
            parse_preset_ref("@1")
