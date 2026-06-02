"""Tests for Axis Planner validator."""

import pytest
from src.models.narrative_ir import NarrativeNode, ChapterIR, ProjectIR
from src.modules.axis_planner.validator import (
    validate_project_ir, has_errors, format_results, ValidationError,
)


def _make_ir(nodes_spec):
    """Build ProjectIR from list of (id, narration, hook, payoff, shot, deps) tuples."""
    nodes = []
    for item in nodes_spec:
        nid = item[0]
        narration = item[1] if len(item) > 1 else "narration text here"
        hook = item[2] if len(item) > 2 else ""
        payoff = item[3] if len(item) > 3 else ""
        shot = item[4] if len(item) > 4 else ""
        deps = item[5] if len(item) > 5 else []
        nodes.append(NarrativeNode(
            id=nid, chapter_id="ch_01",
            narration_text=narration,
            hook=hook, payoff=payoff,
            shot_plan=shot,
            depends_on=list(deps),
        ))
    return ProjectIR(title="Test", chapters=[ChapterIR(id="ch_01", title="Ch1", nodes=nodes)])


class TestStructureValidation:
    def test_empty_project(self):
        ir = ProjectIR(title="Empty")
        errors = validate_project_ir(ir)
        assert has_errors(errors)
        assert any("E001" in repr(e) for e in errors)

    def test_duplicate_ids(self):
        ir = _make_ir([("n_001", "a"), ("n_001", "b"), ("n_002", "c"), ("n_003", "d")])
        errors = validate_project_ir(ir)
        assert has_errors(errors)
        assert any("E002" in repr(e) for e in errors)

    def test_missing_narration(self):
        ir = _make_ir([("n_001", ""), ("n_002", "text"), ("n_003", "text")])
        errors = validate_project_ir(ir)
        assert has_errors(errors)
        assert any("E003" in repr(e) for e in errors)

    def test_valid_structure(self):
        ir = _make_ir([("n_001", "a"), ("n_002", "b"), ("n_003", "c")])
        errors = validate_project_ir(ir)
        assert not has_errors(errors)


class TestHookClosure:
    def test_hook_without_payoff(self):
        ir = _make_ir([
            ("n_001", "intro", "Why?", "", "shot1"),
            ("n_002", "body"), ("n_003", "end"),
        ])
        errors = validate_project_ir(ir)
        assert has_errors(errors)
        assert any("E005" in repr(e) for e in errors)

    def test_hook_with_payoff(self):
        ir = _make_ir([
            ("n_001", "intro", "Why?", "Because", "shot1"),
            ("n_002", "body"), ("n_003", "end"),
        ])
        errors = validate_project_ir(ir)
        assert not has_errors(errors)

    def test_cross_node_hook_invalid_target(self):
        ir = _make_ir([
            ("n_001", "intro", "Why?", "", "shot1"),
            ("n_002", "body"), ("n_003", "end"),
        ])
        ir.chapters[0].nodes[0].hook_resolved_at = "n_999"
        errors = validate_project_ir(ir)
        assert has_errors(errors)
        assert any("E004" in repr(e) for e in errors)


class TestHookPacing:
    def test_long_gap(self):
        ir = _make_ir([
            ("n_001", "a"), ("n_002", "b"), ("n_003", "c"),
            ("n_004", "d"), ("n_005", "e"),
        ])
        errors = validate_project_ir(ir)
        assert any("W002" in repr(e) for e in errors)

    def test_good_pacing(self):
        ir = _make_ir([
            ("n_001", "a"), ("n_002", "b", "hook1", "payoff1"),
            ("n_003", "c"), ("n_004", "d", "hook2", "payoff2"),
            ("n_005", "e"),
        ])
        errors = validate_project_ir(ir)
        assert not any("W002" in repr(e) for e in errors)


class TestShotCoverage:
    def test_low_coverage(self):
        ir = _make_ir([("n_001", "a"), ("n_002", "b"), ("n_003", "c"), ("n_004", "d"), ("n_005", "e")])
        errors = validate_project_ir(ir)
        assert any("W003" in repr(e) for e in errors)

    def test_good_coverage(self):
        ir = _make_ir([
            ("n_001", "a", "", "", "shot1"), ("n_002", "b", "", "", "shot2"),
            ("n_003", "c", "", "", "shot3"), ("n_004", "d"), ("n_005", "e"),
        ])
        errors = validate_project_ir(ir)
        assert not any("W003" in repr(e) for e in errors)


class TestDependencies:
    def test_invalid_dep(self):
        ir = _make_ir([
            ("n_001", "a", "", "", "shot1", ["n_999"]),
            ("n_002", "b"), ("n_003", "c"),
        ])
        errors = validate_project_ir(ir)
        assert has_errors(errors)
        assert any("E006" in repr(e) for e in errors)

    def test_valid_dep(self):
        ir = _make_ir([
            ("n_001", "a", "", "", "shot1", ["n_002"]),
            ("n_002", "b"), ("n_003", "c"),
        ])
        errors = validate_project_ir(ir)
        assert not has_errors(errors)


def test_format_results_empty():
    assert format_results([]) == "All validations passed."


def test_format_results_with_errors():
    errors = [ValidationError("error", "E001", "no nodes")]
    result = format_results(errors)
    assert "errors" in result
    assert "E001" in result
