"""Tests for content audit module."""

import pytest

from src.modules.content_audit import run_audit, ContentAudit


class TestContentAudit:
    def test_empty_source_returns_defaults(self):
        result = ContentAudit()
        assert result.content_type == "general"
        assert result.target_audience == ""
        assert result.core_insights == []
        assert result.visual_opportunities == []

    def test_run_audit_with_empty_text(self):
        result = run_audit("", None)
        assert result["content_type"] == "general"
        assert result["core_insights"] == []

    def test_run_audit_with_whitespace_only(self):
        result = run_audit("   \n  ", None)
        assert result["content_type"] == "general"

    def test_model_dump_serializable(self):
        audit = ContentAudit(
            content_type="tutorial",
            target_audience="beginners",
            core_insights=["insight 1", "insight 2"],
            weak_sections=["section X lacks examples"],
            visual_opportunities=["concept Y: comparison chart"],
            natural_breaks=["after setup section"],
            redundancies=["A and C overlap"],
        )
        d = audit.model_dump()
        assert d["content_type"] == "tutorial"
        assert len(d["core_insights"]) == 2


class TestContentAuditIntegration:
    def test_import_from_init(self):
        from src.modules.content_audit import ContentAudit, run_audit
        assert callable(run_audit)
        assert ContentAudit is not None
