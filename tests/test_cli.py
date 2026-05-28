import sys
sys.path.insert(0, "D:/Workspace/教程到视频")

import json
from unittest import mock
from click.testing import CliRunner

from src.cli import main
from src.models.understanding import ProjectUnderstanding
from src.models.planning import Chapter, Outline
from src.models.scenes import Scene
from src.models.common import SourceBundle


class TestCliBasic:
    def test_main_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "Compile" in result.output

    def test_compile_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["compile", "--help"])
        assert result.exit_code == 0
        assert "REPO_URL" in result.output
        assert "--audience" in result.output
        assert "--output-dir" in result.output

    def test_compile_with_missing_url(self):
        runner = CliRunner()
        result = runner.invoke(main, ["compile"])
        assert result.exit_code != 0

    def test_all_skip_options_listed(self):
        runner = CliRunner()
        result = runner.invoke(main, ["compile", "--help"])
        assert "--skip-collect" in result.output
        assert "--skip-understanding" in result.output
        assert "--skip-planning" in result.output
        assert "--skip-building" in result.output

    def test_valid_audience_choices(self):
        runner = CliRunner()
        result = runner.invoke(main, ["compile", "--help"])
        assert "developer" in result.output
        assert "beginner" in result.output
        assert "researcher" in result.output
        assert "investor" in result.output
        assert "product-demo" in result.output
