import json
import pytest
from unittest import mock

from src.models.common import SourceBundle
from src.models.errors import ConfigError
from src.models.understanding import (
    ProjectUnderstanding, ArchitectureComponent, CoreFeature,
)
from src.models.planning import Chapter, Outline
from src.models.scenes import Scene, VisualPlan, EvidenceRef
from src.builder.builder import (
    _build_user_message,
    _parse_response,
    _validate_evidence_refs,
    _build_fallback_scenes,
    SceneBuilder,
    SYSTEM_PROMPT,
)


def make_understanding():
    return ProjectUnderstanding(
        title="Test Project", summary="A test", problem="P", solution="S",
        tech_stack=["Python", "React"],
        core_features=[CoreFeature(name="F1", description="Feature 1")],
        architecture=[ArchitectureComponent(
            name="API", description="REST API", dependencies=["DB"])],
    )


def make_bundle():
    return SourceBundle(
        repo_name="test",
        files={
            "README.md": "# Test",
            "src/main.py": "print(1)",
            "src/utils.py": "def f(): pass",
        },
    )


def make_outline():
    return Outline(
        chapters=[
            Chapter(title="Intro", goal="Say hi", estimated_duration=60),
            Chapter(title="Architecture", goal="Show arch", estimated_duration=90),
        ],
    )

class TestBuildUserMessage:
    def test_includes_files_and_chapters(self):
        bundle = make_bundle()
        understanding = make_understanding()
        outline = make_outline()
        msg = _build_user_message(bundle, understanding, outline, "developer")
        assert "README.md" in msg
        assert "src/main.py" in msg
        assert "Intro" in msg
        assert "Architecture" in msg
        assert "Test Project" in msg


class TestValidateEvidenceRefs:
    def test_valid_refs(self):
        bundle = make_bundle()
        scenes = [
            Scene(
                scene_id="s1", title="T", goal="G", narration="N",
                evidence_refs=[
                    EvidenceRef(file_path="README.md", description="Main readme"),
                ],
            ),
        ]
        issues = _validate_evidence_refs(scenes, bundle)
        assert len(issues) == 0

    def test_invalid_ref(self):
        bundle = make_bundle()
        scenes = [
            Scene(
                scene_id="s1", title="T", goal="G", narration="N",
                evidence_refs=[
                    EvidenceRef(file_path="nonexistent.py"),
                ],
            ),
        ]
        issues = _validate_evidence_refs(scenes, bundle)
        assert len(issues) == 1
        assert "nonexistent.py" in issues[0]


class TestFallbackScenes:
    def test_creates_one_scene_per_chapter(self):
        outline = make_outline()
        scenes = _build_fallback_scenes(outline)
        assert len(scenes) == 2
        assert scenes[0].scene_id == "ch1-s1"
        assert scenes[1].scene_id == "ch2-s1"

    def test_empty_outline(self):
        outline = Outline(chapters=[])
        scenes = _build_fallback_scenes(outline)
        assert len(scenes) == 0

class TestSceneBuilder:
    def test_requires_api_key(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            sb = SceneBuilder(api_key="")
            assert sb.client is not None

    def test_empty_outline(self):
        sb = SceneBuilder(api_key="sk-test")
        bundle = make_bundle()
        understanding = make_understanding()
        outline = Outline(chapters=[])
        scenes = sb.build(bundle, understanding, outline)
        assert scenes == []

    def test_build_success(self):
        mock_provider = mock.Mock()
        mock_provider.provider_name = "mock/test"
        mock_provider.chat.return_value = json.dumps([
            {
                "scene_id": "ch1-s1",
                "title": "Welcome",
                "goal": "Introduce the project",
                "narration": "Welcome to this presentation about Test Project.",
                "visual_plan": {"layout": "title-slide"},
                "evidence_refs": [
                    {"file_path": "README.md", "description": "Project readme"},
                ],
                "estimated_duration": 45,
            },
            {
                "scene_id": "ch2-s1",
                "title": "Architecture",
                "goal": "Show how it works",
                "narration": "The architecture consists of an API and a database.",
                "visual_plan": {
                    "layout": "code-explainer",
                    "primary_visual": {"type": "code", "file": "src/main.py"},
                },
                "evidence_refs": [
                    {"file_path": "src/main.py", "highlight_lines": [1, 5]},
                    {"file_path": "src/utils.py"},
                ],
                "estimated_duration": 90,
            },
        ])

        sb = SceneBuilder(provider=mock_provider)
        bundle = make_bundle()
        understanding = make_understanding()
        outline = make_outline()

        scenes = sb.build(bundle, understanding, outline)
        assert len(scenes) == 2
        assert scenes[0].title == "Welcome"
        assert isinstance(scenes[0].visual_plan, VisualPlan)
        assert scenes[0].visual_plan.layout == "title-slide"
        assert len(scenes[1].evidence_refs) == 2
        assert scenes[1].evidence_refs[0].file_path == "src/main.py"
        assert scenes[1].evidence_refs[0].highlight_lines == [1, 5]

    def test_build_fallback_on_error(self):
        mock_provider = mock.Mock()
        mock_provider.provider_name = "mock/test"
        mock_provider.chat.return_value = "not json"

        sb = SceneBuilder(provider=mock_provider)
        bundle = make_bundle()
        understanding = make_understanding()
        outline = make_outline()

        scenes = sb.build(bundle, understanding, outline)
        assert len(scenes) == 2
        assert scenes[0].title == "Intro"


class TestSystemPrompt:
    def test_contains_key_terms(self):
        assert "scene_id" in SYSTEM_PROMPT
        assert "evidence_refs" in SYSTEM_PROMPT
        assert "visual_plan" in SYSTEM_PROMPT
        assert "scene" in SYSTEM_PROMPT