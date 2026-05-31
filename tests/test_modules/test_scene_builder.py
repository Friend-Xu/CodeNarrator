"""Tests for Scene Builder (Module 3)."""
import pytest
from src.models.script import Script, ScriptSection, NarrationItem
from src.models.outline import Outline, OutlineChapter, OutlineStep
from src.modules.scene_builder.builder import _script_text, _outline_text, _build
from src.models.scene import ScenePlan

class TestScriptText:
    def test_format(self):
        s = Script(script_id="s1", sections=[ScriptSection(section_id="sec_01", title="Intro", narration=[NarrationItem(id="n_001", text="Hello", target_seconds=5)])])
        t = _script_text(s)
        assert "Intro" in t and "[n_001]" in t

class TestOutlineText:
    def test_format(self):
        o = Outline(outline_id="o1", chapters=[OutlineChapter(chapter_id="ch_01", title="C1", goal="G", steps=[OutlineStep(step_id="ch_01_s01", narration_ref="n_001", visual_goal="Show", interaction="fade_in", duration_sec=10)])])
        t = _outline_text(o)
        assert "ch_01" in t

class TestBuild:
    def test_builds(self):
        data = {"chapters": [{"chapter_id": "ch_01", "theme": "dark-tech", "steps": [{"step_id": "ch_01_s01", "type": "text", "title": "Hello", "narration_ref": "n_001"}]}]}
        plan = _build(data)
        assert len(plan.chapters) == 1
        assert plan.chapters[0].steps[0].title == "Hello"
