"""axis_planner 预设消费测试 — A-010 §3（PassContext.metadata 注入 + prompt 插槽）。"""

import json

import pytest
from pydantic import ValidationError

from src.models.creative_preset import CreativePreset
from src.modules.axis_planner.planner import plan_axes
from src.modules.preset_registry import PresetRegistry


class RecordingProvider:
    """记录 prompts + 按序返回固定 JSON（模拟三个 pass 的 LLM 输出）。"""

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


def _run(monkeypatch, tmp_path, preset=None, responses=None):
    rec = RecordingProvider(responses or [_SPLIT, _HOOK, _SHOT])
    monkeypatch.setattr("src.modules.axis_planner.planner.create_planning_provider",
                        lambda: rec)
    src = tmp_path / "source.md"
    src.write_text("# 权限模式\n\n六种模式控制 Agent 访问。", encoding="utf-8")
    out = plan_axes(str(src), str(tmp_path), preset=preset)
    return rec, out


def test_default_preset_recorded_in_generation_context(monkeypatch, tmp_path):
    """未指定预设 → technical_explainer + default_preset=true（C-030 system_default）。"""
    rec, out = _run(monkeypatch, tmp_path)
    ir = json.loads((tmp_path / "planning" / "project_ir.json").read_text(encoding="utf-8"))
    gc = ir["metadata"]["generation_context"]
    assert gc == {"preset": {"id": "technical_explainer", "version": 1},
                  "source": "builtin", "default_preset": True}


def test_explicit_preset_default_flag_false(monkeypatch, tmp_path):
    rec, out = _run(monkeypatch, tmp_path,
                    preset=PresetRegistry().get("casual_creator"))
    ir = json.loads((tmp_path / "planning" / "project_ir.json").read_text(encoding="utf-8"))
    gc = ir["metadata"]["generation_context"]
    assert gc["preset"]["id"] == "casual_creator" and gc["default_preset"] is False


def test_pass_prompts_receive_preset_blocks(monkeypatch, tmp_path):
    """三个 pass 的 prompt 均注入对应消费字段（narrative / hook / layout+motion）。"""
    rec, out = _run(monkeypatch, tmp_path,
                    preset=PresetRegistry().get("documentary_story"))
    split, hook, shot = rec.prompts
    assert "创作方向" in split and "沉稳冷静" in split and "慢节奏" in split
    assert "钩子策略" in hook and "故事开场" in hook
    assert "画面风格" in shot and "全屏大画面优先" in shot and "静态为主" in shot


def test_preset_accepts_dict_with_validation(monkeypatch, tmp_path):
    data = {
        "preset_id": "custom", "preset_version": 1, "source": "workspace",
        "display": {"name": "自定义"},
        "narrative_direction": {
            "audience_level": "advanced", "tone": "authoritative", "pacing": "fast",
            "hook_strategy": "none", "information_density": "high",
            "sentence_style": "short", "analogy": False, "example_frequency": "low",
        },
        "visual_direction": {
            "color_system": "dark", "typography": "mono", "layout": "fullscreen",
            "motion_language": "static", "illustration_style": "flow",
        },
        "rendering_defaults": {
            "subtitle_style": "none", "transition_style": "cut", "bgm_direction": "minimal",
        },
        "voice_direction": {
            "style": "warm", "speed": "medium", "emotion": "neutral",
        },
    }
    rec, out = _run(monkeypatch, tmp_path, preset=data)
    split, hook = rec.prompts[0], rec.prompts[1]
    assert "权威专业" in split  # tone=authoritative 生效
    assert "不强制开场钩子" in hook  # hook_strategy=none 生效（hook 消费方，不进 splitter）
    ir = json.loads((tmp_path / "planning" / "project_ir.json").read_text(encoding="utf-8"))
    gc = ir["metadata"]["generation_context"]
    assert gc["preset"]["id"] == "custom" and gc["source"] == "workspace"


def test_invalid_preset_raises_no_fallback(monkeypatch, tmp_path):
    """非法枚举 → ValidationError 报错不降级（A-010 §3 校验规则）。"""
    bad = {
        "preset_id": "bad", "preset_version": 1, "source": "workspace",
        "display": {"name": "坏"},
        "narrative_direction": {
            "audience_level": "beginner", "tone": "whatever", "pacing": "medium",
            "hook_strategy": "none", "information_density": "medium",
            "sentence_style": "short", "analogy": True, "example_frequency": "medium",
        },
        "visual_direction": {
            "color_system": "light", "typography": "system", "layout": "split",
            "motion_language": "subtle", "illustration_style": "diagram",
        },
        "rendering_defaults": {
            "subtitle_style": "bottom", "transition_style": "fade", "bgm_direction": "none",
        },
    }
    with pytest.raises(ValidationError):
        _run(monkeypatch, tmp_path, preset=bad)


def test_preset_object_passed_directly(monkeypatch, tmp_path):
    p = CreativePreset.model_validate({
        "preset_id": "obj_style", "preset_version": 1, "source": "workspace",
        "display": {"name": "对象"},
        "narrative_direction": {
            "audience_level": "intermediate", "tone": "playful", "pacing": "slow",
            "hook_strategy": "contrast_first", "information_density": "low",
            "sentence_style": "long", "analogy": False, "example_frequency": "low",
        },
        "visual_direction": {
            "color_system": "vivid", "typography": "system", "layout": "card",
            "motion_language": "dynamic", "illustration_style": "screenshot",
        },
        "rendering_defaults": {
            "subtitle_style": "highlighted", "transition_style": "slide",
            "bgm_direction": "ambient",
        },
        "voice_direction": {
            "style": "warm", "speed": "medium", "emotion": "neutral",
        },
    })
    rec, out = _run(monkeypatch, tmp_path, preset=p)
    assert "轻松幽默" in rec.prompts[0]
