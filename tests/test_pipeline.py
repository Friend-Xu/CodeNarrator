"""Tests for Pipeline Runner and State Manager."""
import os
import pytest
from pathlib import Path
from src.pipeline.runner import PipelineState, PipelineRunner, run_pipeline
from src.pipeline.state_manager import ProjectStateManager


class TestPipelineState:
    def test_defaults(self):
        s = PipelineState()
        assert s.mode == 'run'
        assert s.errors == []
        assert not s.has_errors()

    def test_add_error(self):
        s = PipelineState()
        s.add_error('test error')
        assert s.has_errors()
        assert len(s.errors) == 1

    def test_add_warning(self):
        s = PipelineState()
        s.add_warning('test')
        assert len(s.warnings) == 1


class TestPipelineRunner:
    def test_dry_run(self, tmp_path):
        ws = tmp_path / 'proj'
        ws.mkdir()
        state = PipelineState(workspace_dir=str(ws), mode='dry_run')
        stages = [('s1', lambda s: s), ('s2', lambda s: s)]
        runner = PipelineRunner(stages)
        result = runner.run(state)
        assert not result.has_errors()

    def test_run_all(self, tmp_path):
        ws = tmp_path / 'proj'
        ws.mkdir()
        state = PipelineState(workspace_dir=str(ws), mode='run')
        calls = []
        stages = [
            ('a', lambda s: (calls.append('a'), s)[1]),
            ('b', lambda s: (calls.append('b'), s)[1]),
        ]
        runner = PipelineRunner(stages)
        result = runner.run(state)
        assert calls == ['a', 'b']
        assert not result.has_errors()

    def test_resume_skips_completed(self, tmp_path):
        ws = tmp_path / 'proj'
        ws.mkdir()
        sm = ProjectStateManager(str(ws))
        sm.complete_stage('a')

        state = PipelineState(workspace_dir=str(ws), mode='resume')
        calls = []
        stages = [
            ('a', lambda s: (calls.append('a'), s)[1]),
            ('b', lambda s: (calls.append('b'), s)[1]),
        ]
        runner = PipelineRunner(stages)
        result = runner.run(state)
        assert calls == ['b']

    def test_stops_on_error(self, tmp_path):
        ws = tmp_path / 'proj'
        ws.mkdir()
        state = PipelineState(workspace_dir=str(ws), mode='run')
        calls = []

        def fail(s):
            calls.append('fail')
            raise RuntimeError('boom')

        stages = [
            ('a', lambda s: (calls.append('a'), s)[1]),
            ('fail', fail),
            ('b', lambda s: (calls.append('b'), s)[1]),
        ]
        runner = PipelineRunner(stages)
        result = runner.run(state)
        assert calls == ['a', 'fail']
        assert result.has_errors()


class TestRunPipeline:
    def test_dry_run_all_stages(self, tmp_path):
        ws = tmp_path / 'ws'
        ws.mkdir()
        src = tmp_path / 'test.md'
        src.write_text('# Test', encoding='utf-8')
        state = run_pipeline(str(src), str(ws), mode='dry_run')
        assert not state.has_errors()

    def test_normalize_only(self, tmp_path):
        ws = tmp_path / 'ws'
        ws.mkdir()
        src = tmp_path / 'test.md'
        src.write_text('# Hello', encoding='utf-8')
        state = run_pipeline(str(src), str(ws), stages=['normalize'], mode='run')
        assert not state.has_errors()
        assert os.path.exists(state.source_md_path)
        assert os.path.exists(state.source_meta_path)


class TestStateManager:
    def test_new_workspace(self, tmp_path):
        sm = ProjectStateManager(str(tmp_path))
        assert sm.state.stage == 'init'
        assert sm.state.completed_stages == []

    def test_complete_stage(self, tmp_path):
        sm = ProjectStateManager(str(tmp_path))
        sm.complete_stage('normalize')
        assert 'normalize' in sm.state.completed_stages
        assert sm.is_stage_completed('normalize')

    def test_add_error(self, tmp_path):
        sm = ProjectStateManager(str(tmp_path))
        sm.add_error('test error')
        assert len(sm.state.errors) == 1

    def test_persists_state(self, tmp_path):
        sm = ProjectStateManager(str(tmp_path))
        sm.set_stage('plan_script')
        sm.complete_stage('normalize')
        # Reload
        sm2 = ProjectStateManager(str(tmp_path))
        assert sm2.state.stage == 'plan_script'
        assert 'normalize' in sm2.state.completed_stages
