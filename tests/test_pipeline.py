"""Tests for PipelineRunner state machine."""

from unittest import mock
import pytest

from src.pipeline.runner import (
    PipelineRunner, PipelineState, Stage, _heuristic_understanding,
)
from src.models.common import SourceBundle
from src.models.understanding import ProjectUnderstanding
from src.models.errors import PipelineError, CollectionError


class TestPipelineState:
    def test_defaults(self):
        state = PipelineState(repo_url="https://github.com/x/y")
        assert state.repo_url == "https://github.com/x/y"
        assert state.audience == "developer"
        assert state.current_stage == Stage.COLLECT
        assert state.stage_times == {}
        assert state.warnings == []

    def test_skip_flags(self):
        state = PipelineState(
            repo_url="x",
            skip_collect=True,
            skip_planning=True,
        )
        assert state.skip_collect is True
        assert state.skip_planning is True
        assert state.skip_understanding is False

    def test_record_warning(self):
        state = PipelineState(repo_url="x")
        state.record_warning("test warning")
        assert len(state.warnings) == 1
        assert "test warning" in state.warnings[0]


class TestHeuristicUnderstanding:
    def test_basic(self):
        bundle = SourceBundle(
            repo_name="my-repo",
            files={
                "src/main.py": "print(1)",
                "src/lib.py": "def f(): pass",
                "tests/test_main.py": "import main",
                "README.md": "# My Repo",
            },
        )
        result = _heuristic_understanding(bundle)
        assert isinstance(result, ProjectUnderstanding)
        assert result.title == "my-repo"
        assert "Python" in result.tech_stack
        assert len(result.architecture) >= 1
        assert len(result.core_features) >= 1

    def test_multiple_languages(self):
        bundle = SourceBundle(
            repo_name="poly",
            files={
                "app.ts": "",
                "lib.rs": "",
                "main.go": "",
            },
        )
        result = _heuristic_understanding(bundle)
        lang_set = set(result.tech_stack)
        assert "TypeScript" in lang_set
        assert "Rust" in lang_set
        assert "Go" in lang_set


class TestPipelineRunner:
    def test_skip_stages(self):
        state = PipelineState(
            repo_url="https://github.com/x/y",
            skip_collect=True,
            skip_understanding=True,
            skip_planning=True,
            skip_building=True,
        )
        runner = PipelineRunner()
        success, final_state = runner.run(state)
        # Should fail gracefully — assembly needs data from prior stages
        assert not success

    def test_collection_failure_no_recovery(self):
        state = PipelineState(repo_url="https://github.com/x/nonexistent")
        runner = PipelineRunner()
        success, final_state = runner.run(state)
        assert not success
        assert final_state.current_stage == Stage.COLLECT

    def test_warnings_preserved(self):
        state = PipelineState(repo_url="x")
        state.record_warning("w1")
        state.record_warning("w2")
        assert len(state.warnings) == 2
