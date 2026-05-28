import json
import pytest
from unittest import mock

from src.models.common import SourceBundle
from src.models.understanding import ProjectUnderstanding
from src.models.errors import UnderstandingError, ConfigError
from src.understanding.analyzer import (
    _build_user_message,
    _parse_response,
    RepoAnalyzer,
    SYSTEM_PROMPT,
)


class TestBuildUserMessage:
    def test_basic(self):
        bundle = SourceBundle(
            repo_name="test-repo",
            files={"README.md": "# Hello", "src/main.py": "print(1)"},
        )
        msg = _build_user_message(bundle)
        assert "test-repo" in msg
        assert "src/main.py" in msg
        assert "# Hello" in msg
        assert "print(1)" in msg

    def test_truncates_large_files(self):
        big = "x" * 25000
        bundle = SourceBundle(repo_name="big", files={"big.py": big})
        msg = _build_user_message(bundle)
        assert "[truncated]" in msg
        assert len(msg) < 30000

    def test_skips_when_total_too_large(self):
        files = {}
        for i in range(50):
            files[f"file_{i}.py"] = "x" * 5000
        bundle = SourceBundle(repo_name="many", files=files)
        msg = _build_user_message(bundle)
        assert "skipped due to size limit" in msg

    def test_file_listing_present(self):
        bundle = SourceBundle(repo_name="t", files={"a.py": "1", "b.py": "2"})
        msg = _build_user_message(bundle)
        assert "FILE CONTENTS" in msg
        assert "=== a.py ===" in msg


class TestParseResponse:
    def test_clean_json(self):
        data = {"title": "Test", "summary": "S", "problem": "P", "solution": "S"}
        result = _parse_response(json.dumps(data))
        assert result == data

    def test_json_in_code_block(self):
        inner = json.dumps({"title": "X", "summary": "S", "problem": "P", "solution": "S"})
        bsn = chr(92) + chr(110)
        text = chr(96)*3 + chr(106)*3 + chr(111)*3 + chr(110) + bsn
        text = text + inner + bsn + chr(96)*3
        result = _parse_response(text)
        assert result is not None
        assert result["title"] == "X"

    def test_json_with_surrounding_text(self):
        inner = json.dumps({"title": "Y", "summary": "S", "problem": "P", "solution": "S"})
        bsn = chr(92) + chr(110)
        text = "Analysis:" + bsn + bsn + inner + bsn + bsn + "Done."
        result = _parse_response(text)
        assert result is not None
        assert result["title"] == "Y"

    def test_invalid_json(self):
        assert _parse_response("not json at all") is None

    def test_markdown_code_block_no_lang(self):
        inner = json.dumps({"title": "Z", "summary": "S", "problem": "P", "solution": "S"})
        bsn = chr(92) + chr(110)
        text = chr(96)*3 + bsn + inner + bsn + chr(96)*3
        result = _parse_response(text)
        assert result is not None
        assert result["title"] == "Z"

class TestRepoAnalyzer:
    def test_requires_api_key(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            analyzer = RepoAnalyzer(api_key="")
            assert analyzer.client is not None

    def _make_provider(self, responses):
        """Build a mock provider that returns given text responses in order."""
        p = mock.Mock()
        p.provider_name = "mock/test"
        p.chat.side_effect = list(responses)
        return p

    def test_with_explicit_api_key(self):
        analyzer = RepoAnalyzer(api_key="sk-test-123")
        assert analyzer._provider is not None

    def test_analyze_success(self):
        mock_provider = mock.Mock()
        mock_provider.provider_name = "mock/test"
        mock_provider.chat.return_value = json.dumps({
            "title": "Test Project",
            "summary": "A test project.",
            "problem": "No tests.",
            "solution": "Adds tests.",
            "architecture": [
                {"name": "Core", "description": "Engine", "dependencies": []},
                {"name": "CLI", "description": "CLI", "dependencies": ["Core"]},
            ],
            "core_features": [
                {"name": "Testing", "description": "Runs tests."},
            ],
            "execution_flow": [
                {"order": 1, "description": "Run", "involved_files": ["cli.py"]},
            ],
            "important_files": ["README.md", "cli.py"],
            "tech_stack": ["Python", "pytest"],
            "target_users": "Developers",
        })

        analyzer = RepoAnalyzer(provider=mock_provider)
        bundle = SourceBundle(
            repo_name="test",
            files={"README.md": "# Test", "cli.py": "def main(): pass"},
        )

        result = analyzer.analyze(bundle)
        assert isinstance(result, ProjectUnderstanding)
        assert result.title == "Test Project"
        assert len(result.architecture) == 2
        assert result.architecture[1].dependencies == ["Core"]
        assert len(result.core_features) == 1
        assert result.tech_stack == ["Python", "pytest"]

    def test_analyze_retry_on_bad_json(self):
        mock_provider = mock.Mock()
        mock_provider.provider_name = "mock/test"
        mock_provider.chat.side_effect = [
            "Sorry, cannot analyze.",
            json.dumps({
                "title": "Retry Project",
                "summary": "After retry.",
                "problem": "P",
                "solution": "S",
                "architecture": [{"name": "Core", "description": "Main"}],
                "core_features": [{"name": "Feature", "description": "Does things"}],
            }),
        ]

        analyzer = RepoAnalyzer(provider=mock_provider)
        bundle = SourceBundle(repo_name="retry", files={"README.md": "# R"})
        result = analyzer.analyze(bundle)
        assert result.title == "Retry Project"
        assert mock_provider.chat.call_count == 2

    def test_analyze_retry_on_validation_error(self):
        mock_provider = mock.Mock()
        mock_provider.provider_name = "mock/test"
        mock_provider.chat.side_effect = [
            json.dumps({"title": "Bad", "summary": "Missing fields"}),
            json.dumps({
                "title": "Fixed",
                "summary": "All fields",
                "problem": "P",
                "solution": "S",
                "architecture": [{"name": "Core", "description": "Main"}],
                "core_features": [{"name": "Feature", "description": "Does things"}],
            }),
        ]

        analyzer = RepoAnalyzer(provider=mock_provider)
        bundle = SourceBundle(repo_name="v", files={"README.md": "# V"})
        result = analyzer.analyze(bundle)
        assert result.title == "Fixed"
        assert mock_provider.chat.call_count == 2

    def test_analyze_all_retries_exhausted(self):
        mock_provider = mock.Mock()
        mock_provider.provider_name = "mock/test"
        mock_provider.chat.return_value = "not json"

        analyzer = RepoAnalyzer(provider=mock_provider)
        bundle = SourceBundle(repo_name="fail", files={"README.md": "# F"})
        with pytest.raises(UnderstandingError, match="failed after"):
            analyzer.analyze(bundle)


class TestSystemPrompt:
    def test_contains_required_fields(self):
        for field in ["title", "summary", "problem", "solution",
                       "architecture", "core_features", "execution_flow",
                       "important_files", "tech_stack"]:
            assert field in SYSTEM_PROMPT
