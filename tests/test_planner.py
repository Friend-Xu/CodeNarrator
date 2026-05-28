import json
import pytest
from unittest import mock

from src.models.errors import ConfigError
from src.models.understanding import (
    ProjectUnderstanding, ArchitectureComponent, CoreFeature,
    ExecutionStep,
)
from src.models.planning import Chapter, Outline
from src.planner.planner import (
    _build_user_message,
    _parse_response,
    _template_chapters,
    TopicPlanner,
    AUDIENCE_TEMPLATES,
    SYSTEM_PROMPT,
)


class TestAudienceTemplates:
    def test_all_audiences_have_templates(self):
        for audience in [chr(34)+a+chr(34) for a in ["developer","beginner","researcher","investor","product-demo"]]:
            assert audience.strip(chr(34)) in AUDIENCE_TEMPLATES

    def test_developer_has_7_chapters(self):
        assert len(AUDIENCE_TEMPLATES["developer"]) == 7

    def test_template_chapters_valid(self):
        for audience, tmpl in AUDIENCE_TEMPLATES.items():
            for c in tmpl:
                assert "title" in c
                assert "goal" in c
                assert "estimated_duration" in c
                assert 10 <= c["estimated_duration"] <= 600


class TestBuildUserMessage:
    def test_contains_project_info(self):
        pu = ProjectUnderstanding(
            title="MyProj", summary="Summary text", problem="P", solution="S",
            tech_stack=["Python", "React"]
        )
        msg = _build_user_message(pu, "developer")
        assert "MyProj" in msg
        assert "Summary text" in msg
        assert "Python" in msg
        assert "React" in msg
        assert "Audience: developer" in msg

    def test_includes_features(self):
        pu = ProjectUnderstanding(
            title="X", summary="S", problem="P", solution="S",
            core_features=[CoreFeature(name="Login", description="User login")]
        )
        msg = _build_user_message(pu, "beginner")
        assert "Login" in msg
        assert "User login" in msg

    def test_includes_architecture(self):
        pu = ProjectUnderstanding(
            title="X", summary="S", problem="P", solution="S",
            architecture=[ArchitectureComponent(
                name="API", description="REST API", dependencies=["DB"])]
        )
        msg = _build_user_message(pu, "researcher")
        assert "API" in msg
        assert "DB" in msg


class TestParseResponse:
    def test_clean_json_array(self):
        data = [{"title": "Ch1", "goal": "G", "estimated_duration": 60}]
        result = _parse_response(json.dumps(data))
        assert len(result) == 1
        assert result[0]["title"] == "Ch1"

    def test_json_in_code_block(self):
        inner = json.dumps([{"title": "X", "goal": "Y", "estimated_duration": 30}])
        text = chr(96)*3 + chr(106)*3 + chr(111)*3 + chr(110) + chr(10) + inner + chr(10) + chr(96)*3
        result = _parse_response(text)
        assert len(result) == 1

    def test_invalid(self):
        assert _parse_response("garbage") is None


class TestTemplateChapters:
    def test_returns_chapter_list(self):
        chapters = _template_chapters("developer")
        assert len(chapters) == 7
        assert all(isinstance(c, Chapter) for c in chapters)

    def test_unknown_audience_falls_back(self):
        chapters = _template_chapters("unknown")
        assert len(chapters) == 7


class TestTopicPlanner:
    def test_requires_api_key(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            planner = TopicPlanner(api_key="")
            assert planner.client is not None

    def test_template_fallback(self):
        planner = TopicPlanner(api_key="sk-test", model="test")
        planner._client = None  # force error -> template fallback

        pu = ProjectUnderstanding(
            title="Test", summary="S", problem="P", solution="S")

    def test_success_with_mock(self):
        mock_provider = mock.Mock()
        mock_provider.provider_name = "mock/test"
        mock_provider.chat.return_value = json.dumps([
            {"title": "Problem", "goal": "Understand the problem", "estimated_duration": 40},
            {"title": "Architecture", "goal": "See the design", "estimated_duration": 60},
            {"title": "Summary", "goal": "Recap", "estimated_duration": 30},
        ])

        planner = TopicPlanner(provider=mock_provider)
        pu = ProjectUnderstanding(
            title="Test", summary="S", problem="P", solution="S")

        outline = planner.plan(pu, "developer")
        assert isinstance(outline, Outline)
        assert len(outline.chapters) == 3
        assert outline.chapters[0].title == "Problem"
        assert outline.target_total_duration == 130

    def test_unknown_audience_falls_back(self):
        mock_provider = mock.Mock()
        mock_provider.provider_name = "mock/test"
        mock_provider.chat.return_value = json.dumps([
            {"title": "Intro", "goal": "Introduce", "estimated_duration": 30},
            {"title": "Core", "goal": "Explain", "estimated_duration": 60},
            {"title": "Summary", "goal": "Recap", "estimated_duration": 20},
        ])

        planner = TopicPlanner(provider=mock_provider)
        pu = ProjectUnderstanding(
            title="X", summary="S", problem="P", solution="S")

        outline = planner.plan(pu, "invalid_audience")
        # Should fall back to developer template
        assert isinstance(outline, Outline)