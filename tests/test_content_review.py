"""Tests for content review gate and chapter-level batch extraction."""

import json
import os
import pytest

from src.modules.validation.content_review import review_chapter
from src.modules.content_enricher.enricher import (
    _extract_device_list,
    _build_chapter_prompt,
    mark_step_passed,
    update_step_declaration,
    load_review_status,
)


class FakeProvider:
    """Minimal LLM provider stub returning canned JSON."""

    def __init__(self, response: str):
        self.response = response
        self.calls = []

    def chat(self, *, messages, system, max_tokens):
        self.calls.append((messages, system, max_tokens))
        return self.response


class TestExtractDeviceList:
    def test_array_response(self):
        parsed = [
            {"step_id": "ch_01_s01", "device": "hook", "data": {"headline": "H"}},
            {"step_id": "ch_01_s02", "device": "bar", "data": {"headline": "B"}},
        ]
        out = _extract_device_list(parsed)
        assert len(out) == 2
        assert out[0]["step_id"] == "ch_01_s01"
        assert out[1]["device"] == "bar"

    def test_wrapped_in_steps_key(self):
        parsed = {"steps": [
            {"step_id": "ch_01_s01", "device": "code", "data": {}},
        ]}
        out = _extract_device_list(parsed)
        assert len(out) == 1
        assert out[0]["device"] == "code"

    def test_single_object(self):
        parsed = {"step_id": "ch_01_s01", "device": "statement",
                  "data": {"headline": "X"}}
        out = _extract_device_list(parsed)
        assert len(out) == 1

    def test_invalid_items_skipped(self):
        parsed = [
            {"step_id": "ch_01_s01", "device": "hook", "data": {}},
            {"step_id": "ch_01_s02", "device": "bar"},  # missing data
            "garbage",
            {"no_device": True},
        ]
        out = _extract_device_list(parsed)
        assert len(out) == 1

    def test_empty_and_garbage(self):
        assert _extract_device_list(None) == []
        assert _extract_device_list({}) == []
        assert _extract_device_list("text") == []


class TestReviewChapter:
    def _ctx(self):
        return {
            "chapter_id": "ch_01",
            "title": "权限模式",
            "pool_str": "- 误拦率 0.4%\n- 6 种模式",
            "steps": [
                {"step_id": "ch_01_s01", "narration": "六种模式各有权限边界"},
                {"step_id": "ch_01_s02", "narration": "Auto 模式误拦率仅 0.4%"},
            ],
        }

    def _steps(self):
        return [
            {"step_id": "ch_01_s01", "device": "gauge",
             "data": {"headline": "误拦率", "value": 73}},
            {"step_id": "ch_01_s02", "device": "code",
             "data": {"headline": "配置示例", "code_text": "x"}},
        ]

    def test_flags_issues(self):
        provider = FakeProvider(json.dumps(
            {"issues": [
                {"step_id": "ch_01_s01", "reason": "gauge 数值 73 在 info_pool 中无出处"},
            ]}
        ))
        issues = review_chapter(self._ctx(), self._steps(), provider)
        assert len(issues) == 1
        assert issues[0]["step_id"] == "ch_01_s01"
        assert "无出处" in issues[0]["reason"]

    def test_clean_passes(self):
        provider = FakeProvider('{"issues": []}')
        issues = review_chapter(self._ctx(), self._steps(), provider)
        assert issues == []

    def test_provider_failure_returns_empty(self):
        class BoomProvider:
            def chat(self, **kwargs):
                raise RuntimeError("llm down")
        issues = review_chapter(self._ctx(), self._steps(), BoomProvider())
        assert issues == []

    def test_empty_steps_skips_call(self):
        provider = FakeProvider("{}")
        assert review_chapter(self._ctx(), [], provider) == []
        assert provider.calls == []


class TestBuildChapterPrompt:
    def _ctx(self):
        return {
            "chapter_id": "ch_01",
            "title": "权限模式",
            "pool_str": "- 6 种模式",
            "source_excerpt": "原文节选",
            "steps": [
                {"step_id": "ch_01_s01", "type": "code", "title": "T1",
                 "narration": "N1", "extra": ""},
                {"step_id": "ch_01_s02", "type": "text", "title": "T2",
                 "narration": "N2", "extra": "\n钩子信息: H"},
            ],
        }

    def test_full_chapter_prompt(self):
        p = _build_chapter_prompt(self._ctx())
        assert "ch_01_s01" in p and "ch_01_s02" in p
        assert "输出 JSON 数组，覆盖全部列出的 step_id" in p

    def test_single_step_prompt(self):
        p = _build_chapter_prompt(self._ctx(), only_steps=["ch_01_s02"])
        assert "ch_01_s01" not in p
        assert "ch_01_s02" in p
        assert "仅包含该步一个对象" in p

    def test_feedback_appended(self):
        p = _build_chapter_prompt(self._ctx(), feedback="质检未通过: 假数据")
        assert "质检未通过: 假数据" in p


def _write_enriched(tmp_path, steps):
    scenes = tmp_path / "scenes"
    scenes.mkdir(parents=True, exist_ok=True)
    path = scenes / "enriched_scenes.json"
    path.write_text(json.dumps({"steps": steps}, ensure_ascii=False), encoding="utf-8")
    return str(scenes)


class TestGuiWriteBackApis:
    def test_mark_step_passed(self, tmp_path):
        _write_enriched(tmp_path, [
            {"step_id": "ch_01_s01", "device": "gauge", "data": {"headline": "H"},
             "review": {"status": "flagged", "reason": "数值无出处"}},
        ])
        assert mark_step_passed(str(tmp_path), "ch_01_s01")
        data = json.loads((tmp_path / "scenes" / "enriched_scenes.json").read_text("utf-8"))
        rev = data["steps"][0]["review"]
        assert rev["status"] == "passed"
        assert rev["reason"] == "用户人工确认"

    def test_mark_step_passed_missing_returns_false(self, tmp_path):
        _write_enriched(tmp_path, [])
        assert not mark_step_passed(str(tmp_path), "nope")

    def test_update_step_declaration_renders_and_writes(self, tmp_path):
        _write_enriched(tmp_path, [
            {"step_id": "ch_01_s01", "device": "statement",
             "data": {"headline": "旧"}, "html": "旧"},
        ])
        step = update_step_declaration(
            str(tmp_path), "ch_01_s01", "statement",
            {"headline": "新标题"}, title="T")
        assert step["data"]["headline"] == "新标题"
        assert "新标题" in step["html"]
        data = json.loads((tmp_path / "scenes" / "enriched_scenes.json").read_text("utf-8"))
        assert data["steps"][0]["data"]["headline"] == "新标题"
        assert data["steps"][0]["review"]["status"] == "passed"

    def test_update_step_declaration_missing_file(self, tmp_path):
        # 校验先于文件存在性检查：合法 data + 无 enriched 文件 → None
        assert update_step_declaration(
            str(tmp_path), "x", "statement", {"headline": "H"}) is None

    def test_update_step_declaration_unknown_device_raises(self, tmp_path):
        _write_enriched(tmp_path, [{"step_id": "s1", "device": "x", "data": {}}])
        with pytest.raises(ValueError, match="未知设备"):
            update_step_declaration(str(tmp_path), "s1", "nope", {})

    def test_update_step_declaration_invalid_data_raises(self, tmp_path):
        _write_enriched(tmp_path, [{"step_id": "s1", "device": "x", "data": {}}])
        with pytest.raises(ValueError):
            update_step_declaration(str(tmp_path), "s1", "statement", {"headline": 123})

    def test_load_review_status(self, tmp_path):
        _write_enriched(tmp_path, [
            {"step_id": "s1", "device": "gauge", "data": {},
             "review": {"status": "flagged", "reason": "数值无出处"}},
            {"step_id": "s2", "device": "code", "data": {},
             "review": {"status": "passed", "reason": ""}},
        ])
        statuses = load_review_status(str(tmp_path))
        assert len(statuses) == 2
        assert statuses[0]["step_id"] == "s1"
        assert statuses[0]["review"]["status"] == "flagged"
        assert statuses[1]["device"] == "code"

    def test_load_review_status_missing_file(self, tmp_path):
        assert load_review_status(str(tmp_path)) == []
