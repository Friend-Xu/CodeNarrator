"""Tests for utility modules."""
import os, pytest
from pathlib import Path
from src.utils.file_io import read_text, write_text, read_json, write_json
from src.utils.json_parser import extract_json, parse_json


class TestFileIO:
    def test_write_and_read_text(self, tmp_path):
        p = str(tmp_path / 'test.txt')
        write_text(p, 'hello')
        assert read_text(p) == 'hello'

    def test_read_text_utf8(self, tmp_path):
        p = str(tmp_path / 'cn.txt')
        write_text(p, '你好世界')
        assert read_text(p) == '你好世界'

    def test_write_and_read_json(self, tmp_path):
        p = str(tmp_path / 'data.json')
        write_json(p, {'key': 'value'})
        data = read_json(p)
        assert data['key'] == 'value'

    def test_creates_parent_dirs(self, tmp_path):
        p = str(tmp_path / 'deep' / 'nested' / 'file.txt')
        write_text(p, 'data')
        assert os.path.exists(p)


class TestJSONParser:
    def test_extract_plain_json(self):
        text = '{"key": "value"}'
        assert extract_json(text) == '{"key": "value"}'

    def test_extract_code_block(self):
        text = '```json\n{"a": 1}\n```'
        result = extract_json(text)
        assert '"a": 1' in result

    def test_parse_valid(self):
        data = parse_json('{"x": 42}')
        assert data == {'x': 42}

    def test_parse_code_block(self):
        data = parse_json('```json\n{"y": "z"}\n```')
        assert data == {'y': 'z'}

    def test_parse_invalid(self):
        data = parse_json('not json at all')
        assert data == {}

    def test_parse_truncated(self):
        data = parse_json('{"a": [1, 2, 3')
        assert data == {'a': [1, 2, 3]}
