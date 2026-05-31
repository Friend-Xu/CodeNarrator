"""Shared pytest fixtures."""

import pytest
from pathlib import Path

FIXTURES = Path(__file__).parent / 'tests' / 'fixtures'

@pytest.fixture
def sample_article() -> str:
    path = FIXTURES / 'sample_article.md'
    return path.read_text(encoding='utf-8') if path.exists() else '# Test'

@pytest.fixture
def tmp_workspace(tmp_path) -> Path:
    ws = tmp_path / 'test_project'
    ws.mkdir()
    return ws
