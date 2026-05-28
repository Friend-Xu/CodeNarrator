import json
import os
import tempfile
from pathlib import Path

from src.models.common import Metadata
from src.models.understanding import ProjectUnderstanding
from src.models.planning import Chapter, Outline
from src.models.scenes import Scene, VisualPlan, EvidenceRef
from src.models.presentation import PresentationIR, Style
from src.ir.assembler import IRAssembler
from src.ir.exporter import export_ir


def make_ir(with_scenes=True):
    metadata = Metadata(
        title="Test Project", source_url="https://github.com/x/y",
        audience="developer",
    )
    understanding = ProjectUnderstanding(
        title="Test Project", summary="A test", problem="P", solution="S",
        tech_stack=["Python"],
    )
    outline = Outline(chapters=[
        Chapter(title="Intro", goal="Say hi", estimated_duration=60),
    ])
    scenes = []
    if with_scenes:
        scenes = [
            Scene(scene_id="s1", title="Intro", goal="G", narration="Hello"),
        ]
    style = Style()
    return PresentationIR(
        metadata=metadata, understanding=understanding,
        outline=outline, scenes=scenes, style=style,
    )


class TestIRAssembler:
    def test_assemble_basic(self):
        a = IRAssembler()
        ir = a.assemble(
            "https://github.com/x/y",
            ProjectUnderstanding(title="T", summary="S", problem="P", solution="S"),
            Outline(chapters=[Chapter(title="C1", goal="G", estimated_duration=30)]),
            [Scene(scene_id="s1", title="T", goal="G", narration="N")],
        )
        assert ir.metadata.title == "T"
        assert len(ir.scenes) == 1

    def test_assemble_uses_default_style(self):
        a = IRAssembler()
        ir = a.assemble(
            "url",
            ProjectUnderstanding(title="T", summary="S", problem="P", solution="S"),
            Outline(chapters=[]),
            [],
        )
        assert ir.style.theme == "dark-tech"

    def test_assemble_custom_style(self):
        a = IRAssembler()
        ir = a.assemble(
            "url",
            ProjectUnderstanding(title="T", summary="S", problem="P", solution="S"),
            Outline(chapters=[]),
            [],
            style=Style(theme="light", primary_color="#FF0000"),
        )
        assert ir.style.theme == "light"
        assert ir.style.primary_color == "#FF0000"


class TestValidation:
    def test_empty_scenes_warns(self):
        a = IRAssembler()
        ir = make_ir(with_scenes=False)
        warnings = a.validate(ir)
        assert len(warnings) >= 1

    def test_code_explainer_without_evidence(self):
        a = IRAssembler()
        ir = make_ir(with_scenes=True)
        ir.scenes[0].visual_plan.layout = "code-explainer"
        ir.scenes[0].evidence_refs = []
        warnings = a.validate(ir)
        assert any("code-explainer" in w for w in warnings)

    def test_valid_passes(self):
        a = IRAssembler()
        ir = make_ir(with_scenes=True)
        ir.scenes[0].visual_plan.layout = "bullet-list"
        warnings = a.validate(ir)
        assert len(warnings) == 0


class TestExport:
    def test_export_creates_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            ir = make_ir()
            path = export_ir(ir, output_dir=tmp, filename="test.json")
            assert os.path.exists(path)
            data = json.loads(open(path).read())
            assert data["metadata"]["title"] == "Test Project"

    def test_export_creates_output_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            subdir = Path(tmp) / "nested" / "dir"
            ir = make_ir()
            path = export_ir(ir, output_dir=str(subdir), filename="out.json")
            assert os.path.exists(path)