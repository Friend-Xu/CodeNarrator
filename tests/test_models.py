import pytest
import json
from datetime import datetime

from src.models.common import Metadata, SourceBundle
from src.models.understanding import (
    ProjectUnderstanding, ArchitectureComponent, CoreFeature, ExecutionStep,
)
from src.models.planning import Chapter, Outline
from src.models.scenes import EvidenceRef, VisualPlan, Scene
from src.models.presentation import (
    ColorScheme, Style, PresentationIR, DARK_TECH, LIGHT_MINIMAL,
    ACADEMIC, CORPORATE, THEME_PRESETS, resolve_style,
)


class TestMetadata:
    def test_defaults(self):
        m = Metadata(title="Test Project", source_url="https://github.com/x/y")
        assert m.title == "Test Project"
        assert m.audience == "developer"
        assert m.language == "zh-CN"
        assert isinstance(m.generated_at, datetime)

    def test_invalid_audience(self):
        with pytest.raises(ValueError):
            Metadata(title="X", source_url="u", audience="invalid")

    def test_missing_required(self):
        with pytest.raises(ValueError):
            Metadata()

    def test_serialization(self):
        m = Metadata(title="T", source_url="https://x")
        data = json.loads(m.model_dump_json())
        assert data["title"] == "T"
        assert data["source_url"] == "https://x"


class TestSourceBundle:
    def test_empty(self):
        s = SourceBundle(repo_name="test")
        assert s.files == {}

    def test_with_files(self):
        s = SourceBundle(repo_name="test", files={"README.md": "# Hello", "src/main.py": "print(1)"})
        assert len(s.files) == 2
        data = json.loads(s.model_dump_json())
        assert "README.md" in data["files"]


class TestProjectUnderstanding:
    def test_minimal(self):
        pu = ProjectUnderstanding(
            title="T", summary="S", problem="P", solution="S"
        )
        assert pu.title == "T"
        assert pu.architecture == []

    def test_full(self):
        pu = ProjectUnderstanding(
            title="Web App",
            summary="A web app",
            problem="No web app",
            solution="This web app",
            architecture=[
                ArchitectureComponent(
                    name="Frontend", description="React SPA", dependencies=["API"]
                ),
                ArchitectureComponent(name="API", description="REST API"),
            ],
            core_features=[CoreFeature(name="Login", description="User auth")],
            execution_flow=[
                ExecutionStep(order=1, description="User visits page", involved_files=["index.html"]),
            ],
            important_files=["README.md", "src/main.py"],
            tech_stack=["Python", "React"],
            target_users="Developers",
        )
        assert len(pu.architecture) == 2
        assert pu.architecture[0].dependencies == ["API"]
        data = json.loads(pu.model_dump_json())
        assert data["title"] == "Web App"


class TestOutline:
    def test_valid(self):
        c1 = Chapter(title="Intro", goal="Introduce the project", estimated_duration=30)
        c2 = Chapter(title="Architecture", goal="Explain architecture", estimated_duration=90)
        o = Outline(chapters=[c1, c2])
        assert len(o.chapters) == 2
        assert o.target_total_duration == 600

    def test_duration_range(self):
        with pytest.raises(ValueError):
            Chapter(title="X", goal="Y", estimated_duration=0)
        with pytest.raises(ValueError):
            Chapter(title="X", goal="Y", estimated_duration=1000)


class TestVisualPlan:
    def test_defaults(self):
        vp = VisualPlan()
        assert vp.layout == "bullet-list"
        assert vp.primary_visual is None

    def test_code_explainer(self):
        vp = VisualPlan(
            layout="code-explainer",
            primary_visual={"type": "code", "file": "src/main.py", "highlight_lines": [10, 25]},
            animation_hint="step-reveal",
        )
        assert vp.layout == "code-explainer"
        assert vp.primary_visual["type"] == "code"


class TestScene:
    def test_minimal(self):
        s = Scene(scene_id="s01", title="Start", goal="Get started", narration="Hello world")
        assert s.scene_id == "s01"
        assert s.estimated_duration == 30
        assert isinstance(s.visual_plan, VisualPlan)

    def test_with_evidence(self):
        ref = EvidenceRef(
            file_path="src/pipeline.py",
            description="Main pipeline file",
            highlight_lines=[20, 45],
        )
        s = Scene(
            scene_id="s02",
            title="Pipeline",
            goal="Explain pipeline",
            narration="The pipeline processes data...",
            evidence_refs=[ref],
            estimated_duration=45,
        )
        assert len(s.evidence_refs) == 1
        assert s.evidence_refs[0].file_path == "src/pipeline.py"

    def test_duration_range(self):
        with pytest.raises(ValueError):
            Scene(scene_id="x", title="T", goal="G", narration="N", estimated_duration=0)
        with pytest.raises(ValueError):
            Scene(scene_id="x", title="T", goal="G", narration="N", estimated_duration=500)


class TestEvidenceRef:
    def test_minimal(self):
        r = EvidenceRef(file_path="README.md")
        assert r.file_path == "README.md"
        assert r.description == ""
        assert r.highlight_lines is None

    def test_with_lines(self):
        r = EvidenceRef(file_path="src/app.py", highlight_lines=[1, 50])
        assert r.highlight_lines == [1, 50]
        data = json.loads(r.model_dump_json())
        assert data["highlight_lines"] == [1, 50]


class TestPresentationIR:
    def test_full_assembly(self):
        ir = PresentationIR(
            metadata=Metadata(title="My Project", source_url="https://github.com/x/y"),
            understanding=ProjectUnderstanding(
                title="My Project", summary="Cool project",
                problem="No code", solution="This code",
                tech_stack=["Python"],
            ),
            outline=Outline(chapters=[
                Chapter(title="Intro", goal="Introduce"),
                Chapter(title="Deep Dive", goal="Explain details"),
            ]),
            scenes=[
                Scene(scene_id="s01", title="Welcome", goal="Say hi", narration="Welcome to this talk."),
                Scene(
                    scene_id="s02",
                    title="Code",
                    goal="Show code",
                    narration="Here is the code.",
                    evidence_refs=[EvidenceRef(file_path="src/main.py")],
                    visual_plan=VisualPlan(layout="code-explainer"),
                ),
            ],
        )
        assert len(ir.scenes) == 2
        assert ir.style.theme == "dark-tech"

        json_str = ir.model_dump_json()
        data = json.loads(json_str)
        assert data["metadata"]["title"] == "My Project"
        assert len(data["scenes"]) == 2
        assert data["scenes"][1]["evidence_refs"][0]["file_path"] == "src/main.py"

    def test_empty_scenes_allowed(self):
        ir = PresentationIR(
            metadata=Metadata(title="T", source_url="u"),
            understanding=ProjectUnderstanding(title="T", summary="S", problem="P", solution="S"),
            outline=Outline(chapters=[]),
            scenes=[],
        )
        assert ir.scenes == []


class TestColorScheme:
    def test_defaults(self):
        cs = ColorScheme()
        assert cs.bg == "#0d1117"
        assert cs.accent == "#00D4AA"

    def test_custom(self):
        cs = ColorScheme(bg="#fff", text="#000", accent="#f00")
        assert cs.bg == "#fff"
        assert cs.text == "#000"


class TestThemePresets:
    def test_dark_tech(self):
        assert DARK_TECH.theme == "dark-tech"
        assert DARK_TECH.color_scheme.bg == "#0d1117"

    def test_light_minimal(self):
        assert LIGHT_MINIMAL.theme == "light-minimal"
        assert LIGHT_MINIMAL.color_scheme.bg == "#ffffff"

    def test_academic(self):
        assert ACADEMIC.theme == "academic"
        assert "8b5cf6" in ACADEMIC.primary_color

    def test_corporate(self):
        assert CORPORATE.theme == "corporate"
        assert CORPORATE.color_scheme.text == "#134e4a"

    def test_all_presets_registered(self):
        assert set(THEME_PRESETS.keys()) == {"dark-tech", "light-minimal", "academic", "corporate"}


class TestResolveStyle:
    def test_none_returns_dark_tech(self):
        s = resolve_style(None)
        assert s.theme == "dark-tech"

    def test_explicit_preset(self):
        s = resolve_style(preset="light-minimal")
        assert s.theme == "light-minimal"
        assert s.color_scheme.bg == "#ffffff"

    def test_unknown_preset_falls_back(self):
        s = resolve_style(preset="nonexistent")
        assert s.theme == "dark-tech"

    def test_merge_override(self):
        custom = Style(theme="dark-tech", primary_color="#ff0000")
        s = resolve_style(custom)
        assert s.primary_color == "#ff0000"
        assert s.color_scheme.bg == "#0d1117"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
