"""core/models.py 单测 — IR 模型强校验（合法通过 / 非法拒绝）。"""

import pytest
from pydantic import ValidationError

from src.core.models import Script, ScriptStep, StepPurpose


def _step(**overrides):
    base = {
        "id": "n_001",
        "purpose": {"intent": "explain", "key_message": "一句话摘要"},
        "narration": "口语化口播正文",
        "duration_sec": 8,
        "visual_hint": "概念卡片",
    }
    base.update(overrides)
    return base


def _script():
    return {"title": "标题", "chapters": [{"id": "ch_01", "title": "章节",
                                          "purpose": "观众将获得", "duration_sec": 40,
                                          "steps": [_step()]}]}


def test_valid_script_passes():
    s = Script.model_validate(_script())
    assert s.chapters[0].steps[0].id == "n_001"


def test_intent_must_be_closed_enum():
    with pytest.raises(ValidationError):
        ScriptStep.model_validate(_step(purpose={"intent": "自由文本", "key_message": "x"}))


def test_unknown_fields_rejected():
    """extra=forbid：Agent 输出夹带布局/状态字段 → 强校验拒绝。"""
    with pytest.raises(ValidationError):
        ScriptStep.model_validate(_step(extra_field="layout: x=10"))


def test_duration_out_of_range_rejected():
    with pytest.raises(ValidationError):
        ScriptStep.model_validate(_step(duration_sec=0))


def test_audio_is_pointer_without_version():
    s = ScriptStep.model_validate(_step(audio={"artifact_id": "audio_n_001"}))
    assert s.audio == {"artifact_id": "audio_n_001"}


def test_series_id_default_empty():
    s = Script.model_validate(_script())
    assert s.series_id == ""
