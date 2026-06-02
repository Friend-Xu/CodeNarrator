"""Tests for Narrative IR data model."""

import pytest
from src.models.narrative_ir import NarrativeNode, ChapterIR, ProjectIR, BeatType, EmotionState


class TestNarrativeNode:
    def test_minimal_node(self):
        n = NarrativeNode(id="n_001", chapter_id="ch_01")
        assert n.id == "n_001"
        assert n.beat_type == BeatType.NARRATION
        assert n.narration_text == ""
        assert n.duration_sec == 8.0

    def test_full_node(self):
        n = NarrativeNode(
            id="n_001", chapter_id="ch_01",
            purpose="Explain something",
            narration_text="Hello world",
            hook="Why?", payoff="Because.",
            visual_goal="Show code", shot_plan="Left code, right output",
            duration_sec=12, depends_on=["n_000"],
        )
        assert n.purpose == "Explain something"
        assert n.depends_on == ["n_000"]
        assert n.duration_sec == 12

    def test_reserved_fields(self):
        n = NarrativeNode(
            id="n_001", chapter_id="ch_01",
            foreshadow="Hint about later",
            emotion_state=EmotionState.EXCITED,
            emotion_intensity=8,
            bgm_cue="build_up",
        )
        assert n.foreshadow == "Hint about later"
        assert n.emotion_state == EmotionState.EXCITED
        assert n.emotion_intensity == 8
        assert n.bgm_cue == "build_up"

    def test_duration_bounds(self):
        with pytest.raises(ValueError):
            NarrativeNode(id="n_001", chapter_id="ch_01", duration_sec=0)

    def test_emotion_intensity_bounds(self):
        with pytest.raises(ValueError):
            NarrativeNode(id="n_001", chapter_id="ch_01", emotion_intensity=0)
        with pytest.raises(ValueError):
            NarrativeNode(id="n_001", chapter_id="ch_01", emotion_intensity=11)


class TestChapterIR:
    def test_empty_chapter(self):
        c = ChapterIR(id="ch_01")
        assert c.node_count == 0
        assert c.total_duration == 0

    def test_chapter_with_nodes(self):
        nodes = [
            NarrativeNode(id="n_001", chapter_id="ch_01", duration_sec=10),
            NarrativeNode(id="n_002", chapter_id="ch_01", duration_sec=8),
            NarrativeNode(id="n_003", chapter_id="ch_01", duration_sec=12),
        ]
        c = ChapterIR(id="ch_01", title="Test", nodes=nodes)
        assert c.node_count == 3
        assert c.total_duration == 30


class TestProjectIR:
    def test_empty_project(self):
        p = ProjectIR(title="Test")
        assert p.all_nodes() == []
        assert p.total_duration == 0

    def test_all_nodes(self):
        c1 = ChapterIR(id="ch_01", nodes=[
            NarrativeNode(id="n_001", chapter_id="ch_01"),
            NarrativeNode(id="n_002", chapter_id="ch_01"),
        ])
        c2 = ChapterIR(id="ch_02", nodes=[
            NarrativeNode(id="n_003", chapter_id="ch_02"),
            NarrativeNode(id="n_004", chapter_id="ch_02"),
        ])
        p = ProjectIR(title="Test", chapters=[c1, c2])
        assert len(p.all_nodes()) == 4

    def test_node_by_id(self):
        n = NarrativeNode(id="n_042", chapter_id="ch_01")
        p = ProjectIR(title="Test", chapters=[ChapterIR(id="ch_01", nodes=[n])])
        assert p.node_by_id("n_042") is not None
        assert p.node_by_id("n_999") is None
        assert p.node_by_id("n_042").id == "n_042"
