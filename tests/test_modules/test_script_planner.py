"""Tests for Script Planner (Module 2)."""

import pytest
from src.models.script import Script, ScriptSection, NarrationItem
from src.models.outline import Outline, OutlineChapter, OutlineStep
from src.modules.script_planner.planner import (
    _build_script, _build_outline, _validate_refs, _script_to_markdown,
)


class TestBuildScript:
    def test_parses_sections(self):
        data = {"sections": [{"section_id": "sec_01", "title": "Intro", "narration": [{"id": "n_001", "text": "Hello", "target_seconds": 5}]}]}
        s = _build_script(data)
        assert len(s.sections) == 1
        assert s.sections[0].narration[0].text == "Hello"

    def test_empty_input(self):
        s = _build_script({})
        assert s.script_id == "script_001"


class TestBuildOutline:
    def test_parses_chapters(self):
        script = Script(script_id="s1", sections=[ScriptSection(section_id="sec_01", title="T", narration=[NarrationItem(id="n_001", text="H", target_seconds=5)])])
        data = {"chapters": [{"chapter_id": "ch_01", "title": "C1", "goal": "G", "steps": [{"step_id": "ch_01_s01", "narration_ref": "n_001", "visual_goal": "Show", "interaction": "fade_in", "duration_sec": 10}]}]}
        o = _build_outline(data, script)
        assert len(o.chapters) == 1
        assert o.chapters[0].steps[0].visual_goal == "Show"
