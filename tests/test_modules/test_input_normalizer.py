"""Tests for Input Normalizer (Module 1)."""

import os
import pytest
from src.modules.input_normalizer.normalizer import normalize, _clean_srt, _detect_type


class TestDetectType:
    def test_srt_detected(self):
        assert _detect_type("test.srt") == "srt"

    def test_markdown_detected(self):
        assert _detect_type("test.md") == "markdown"

    def test_text_fallback(self):
        assert _detect_type("test.txt") == "text"


class TestCleanSRT:
    def test_removes_timestamps(self):
        srt = "1\n00:00:01,000 --> 00:00:05,000\nHello world\n"
        result = _clean_srt(srt)
        assert "Hello world" in result
        assert "-->" not in result

    def test_joins_lines(self):
        srt = "1\n00:00:01,000 --> 00:00:05,000\nLine one\n2\n00:00:05,000 --> 00:00:08,000\nLine two\n"
        result = _clean_srt(srt)
        assert "Line one" in result
        assert "Line two" in result

    def test_removes_digits(self):
        srt = "42\n00:00:01,000 --> 00:00:05,000\nActual content\n"
        result = _clean_srt(srt)
        assert "Actual content" in result


class TestNormalize:
    def test_creates_source_md(self, tmp_workspace, sample_article):
        md = tmp_workspace / "input.md"
        md.write_text(sample_article, encoding="utf-8")
        src, meta = normalize(str(md), str(tmp_workspace))
        assert os.path.exists(src)
        content = open(src, encoding="utf-8").read()
        assert len(content) > 0

    def test_creates_source_meta(self, tmp_workspace, sample_article):
        md = tmp_workspace / "test.md"
        md.write_text(sample_article, encoding="utf-8")
        src, meta = normalize(str(md), str(tmp_workspace))
        assert os.path.exists(meta)
