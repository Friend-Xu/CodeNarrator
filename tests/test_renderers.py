"""renderers 单测 — Scene Registry 4 类渲染 + 注册表模式 + 占位符渲染。"""

import pytest

from src.renderers.html.registry import SCENE_REGISTRY, HtmlRenderer
from src.renderers.html.tokens import load_tokens

STATEMENT = {"type": "statement", "step_id": "n_001", "headline": "为什么删除 Patch",
             "body": [{"kind": "text", "content": "因为膨胀"}]}
COMPARISON = {"type": "comparison", "step_id": "n_002",
              "items": [{"title": "A", "points": ["读放行"]},
                        {"title": "B", "points": ["全部放行"]}]}
CODE = {"type": "code", "step_id": "n_003", "language": "python",
        "snippet": "permission = bypass()", "highlight": ["bypass"]}
FLOW = {"type": "flow", "step_id": "n_004",
        "nodes": [{"id": "a", "label": "Material"}, {"id": "b", "label": "Script"}]}


@pytest.mark.parametrize("scene,expect", [
    (STATEMENT, "为什么删除 Patch"),
    (COMPARISON, "<div class='cols'>"),
    (CODE, "<pre class='lang-python'>"),
    (FLOW, "<div class='flow-line'>"),
])
def test_registered_types_render_required_elements(scene, expect):
    out = HtmlRenderer().render(scene)
    assert expect in out["content"]["html"]


def test_registry_m1_only_four_types():
    assert set(SCENE_REGISTRY) == {"statement", "comparison", "code", "flow"}
    assert "timeline" not in SCENE_REGISTRY  # M2 注册
    assert "summary" not in SCENE_REGISTRY


def test_unregistered_type_rejected():
    with pytest.raises(ValueError, match="未注册"):
        HtmlRenderer().render({"type": "timeline", "step_id": "n_005", "entries": []})


def test_reference_renders_placeholder():
    """素材缺失不阻塞：reference → 占位符渲染（A-001）。"""
    scene = {"type": "statement", "step_id": "n_006", "headline": "H",
             "body": [{"kind": "reference", "source": "material/image01",
                       "content": "设置页面截图"}]}
    out = HtmlRenderer().render(scene)
    html = out["content"]["html"]
    assert "asset-placeholder" in html
    assert "素材占位" in html
    assert "material/image01" in html


def test_output_artifact_shape():
    out = HtmlRenderer().render(STATEMENT)
    assert out["artifact_id"] == "preview_n_001"
    assert out["content"]["step_id"] == "n_001"


def test_tokens_load_default():
    t = load_tokens()
    assert t["color"]["bg"] and t["font"]["family"]


def test_html_escapes_content():
    scene = {"type": "statement", "step_id": "n_007", "headline": "<script>alert(1)</script>",
             "body": [{"kind": "text", "content": "<b>粗体</b>"}]}
    html = HtmlRenderer().render(scene)["content"]["html"]
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html
