
import os
import tempfile
from pathlib import Path

from src.models.common import Metadata
from src.models.understanding import ProjectUnderstanding
from src.models.planning import Chapter, Outline
from src.models.scenes import Scene, VisualPlan, EvidenceRef
from src.models.presentation import PresentationIR, Style
from src.adapters.html.renderer import render_html, _render_scene


def make_ir(with_code=False):
    scenes = []
    if with_code:
        scenes = [
            Scene(
                scene_id="s1", title="Welcome", goal="Say hello",
                narration="Welcome to this talk.",
                visual_plan=VisualPlan(
                    layout="code-explainer",
                    primary_visual={"type": "code", "file": "src/main.py", "highlight_lines": [1, 10]},
                ),
                evidence_refs=[
                    EvidenceRef(file_path="README.md", description="Main readme"),
                    EvidenceRef(file_path="src/main.py", highlight_lines=[1, 10]),
                ],
            ),
            Scene(scene_id="s2", title="End", goal="Say bye", narration="Thank you."),
        ]
    else:
        scenes = [
            Scene(scene_id="s1", title="Intro", goal="G", narration="Hello"),
        ]

    return PresentationIR(
        metadata=Metadata(
            title="Test Project", source_url="https://github.com/x/y",
            audience="developer",
        ),
        understanding=ProjectUnderstanding(
            title="Test Project", summary="A test", problem="P", solution="S",
            tech_stack=["Python"],
        ),
        outline=Outline(chapters=[
            Chapter(title="Intro", goal="Say hi", estimated_duration=60),
        ]),
        scenes=scenes,
        style=Style(),
    )


class TestRenderScene:
    def test_includes_title_and_narration(self):
        scene = Scene(scene_id="s1", title="My Title", goal="Learn", narration="Hello world")
        html = _render_scene(scene, 0, 3)
        assert "My Title" in html
        assert "Hello world" in html
        assert "1 / 3" in html

    def test_includes_evidence(self):
        scene = Scene(
            scene_id="s1", title="T", goal="G", narration="N",
            evidence_refs=[EvidenceRef(file_path="test.py", description="Test file")],
        )
        html = _render_scene(scene, 0, 1)
        assert "test.py" in html
        assert "Test file" in html


class TestRenderHtml:
    def test_creates_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            ir = make_ir()
            path = render_html(ir, output_dir=tmp, filename="test.html")
            assert os.path.exists(path)
            content = open(path, encoding="utf-8").read()
            assert "<!DOCTYPE html>" in content
            assert "Test Project" in content

    def test_includes_all_scenes(self):
        with tempfile.TemporaryDirectory() as tmp:
            ir = make_ir()
            path = render_html(ir, output_dir=tmp, filename="multi.html")
            content = open(path, encoding="utf-8").read()
            assert "s1" in content

    def test_includes_evidence_in_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            ir = make_ir(with_code=True)
            path = render_html(ir, output_dir=tmp, filename="evidence.html")
            content = open(path, encoding="utf-8").read()
            assert "README.md" in content
            assert "src/main.py" in content

    def test_creates_output_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            ir = make_ir()
            subdir = Path(tmp) / "nested" / "out"
            path = render_html(ir, output_dir=str(subdir), filename="page.html")
            assert os.path.exists(path)
