"""Tests for Validation module."""
import os, pytest
from pathlib import Path
from src.utils.file_io import write_text, write_json
from src.modules.validation.reviewer import validate_chapter


class TestValidateChapter:
    def test_valid_chapter(self, tmp_path):
        cd = tmp_path / 'ch_01'
        cd.mkdir()
        html = '<html><style>:root { --bg: #fff; }</style><script>function renderStep(i){}</script></html>'
        write_text(str(cd / 'index.html'), html)
        from src.models.chapter import ChapterManifest
        write_json(str(cd / 'chapter_manifest.json'), ChapterManifest(chapter_id='ch_01').model_dump())
        result = validate_chapter(str(cd))
        assert result['passed']

    def test_missing_html(self, tmp_path):
        cd = tmp_path / 'ch_01'
        cd.mkdir()
        from src.models.chapter import ChapterManifest
        write_json(str(cd / 'chapter_manifest.json'), ChapterManifest(chapter_id='ch_01').model_dump())
        result = validate_chapter(str(cd))
        assert not result['passed']
        assert any('index.html' in i for i in result['issues'])

    def test_missing_css_vars(self, tmp_path):
        cd = tmp_path / 'ch_01'
        cd.mkdir()
        write_text(str(cd / 'index.html'), '<html></html>')
        result = validate_chapter(str(cd))
        assert not result['passed']

    def test_missing_nav_js(self, tmp_path):
        cd = tmp_path / 'ch_01'
        cd.mkdir()
        write_text(str(cd / 'index.html'), '<html><style>:root { --bg: #fff; }</style></html>')
        result = validate_chapter(str(cd))
        assert not result['passed']
