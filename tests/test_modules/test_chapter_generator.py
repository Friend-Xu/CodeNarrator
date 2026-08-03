"""Tests for Chapter Generator (Module 4)."""
import os, pytest
from src.models.scene import ScenePlan, SceneChapter, SceneStep
from src.modules.chapter_generator.generator import generate_chapters
from src.utils.file_io import write_json

@pytest.fixture
def sample_sp(tmp_path):
    plan = ScenePlan(scene_plan_id="t1", chapters=[
        SceneChapter(chapter_id="ch_01", theme="dark-tech", steps=[
            SceneStep(step_id="ch_01_s01", type="text", title="Welcome", narration_ref="n_001"),
            SceneStep(step_id="ch_01_s02", type="code", title="Code", narration_ref="n_002"),
        ]),
    ])
    sp = tmp_path / "scene_plan.json"
    write_json(str(sp), plan.model_dump())
    return str(sp)

@pytest.fixture
def tmp_workspace_with_vendor(tmp_workspace):
    """预置本地 vendor 资源，避免测试触发网络下载。"""
    from src.utils.vendor import vendor_dir, VENDOR_FILES
    vd = vendor_dir(str(tmp_workspace))
    vd.mkdir(parents=True, exist_ok=True)
    for name in VENDOR_FILES:
        (vd / name).write_bytes(b"x" * 2000)
    return tmp_workspace

class TestGenerateChapters:
    def test_creates_html(self, sample_sp, tmp_workspace_with_vendor):
        d, ms = generate_chapters(sample_sp, str(tmp_workspace_with_vendor))
        assert os.path.exists(os.path.join(d, "ch_01", "index.html"))
        assert ms[0].status == "generated"

    def test_html_has_steps(self, sample_sp, tmp_workspace_with_vendor):
        d, ms = generate_chapters(sample_sp, str(tmp_workspace_with_vendor))
        html = open(os.path.join(d, "ch_01", "index.html"), encoding="utf-8").read()
        assert "Welcome" in html and "Code" in html

    def test_html_has_css_vars(self, sample_sp, tmp_workspace_with_vendor):
        d, ms = generate_chapters(sample_sp, str(tmp_workspace_with_vendor))
        html = open(os.path.join(d, "ch_01", "index.html"), encoding="utf-8").read()
        assert "--bg" in html and "--accent" in html
