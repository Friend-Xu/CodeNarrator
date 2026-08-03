"""core/scenes.py 单测 — Scene IR tagged union + Capability Registry + Anti-pattern 守卫。"""

import pytest
from pydantic import ValidationError

from src.core.scenes import (CAPABILITY_REGISTRY, parse_scene, registry_violations,
                             scene_adapter)

STATEMENT = {"type": "statement", "purpose": "解释核心概念",
             "headline": "Patch 为什么被删除",
             "body": [{"kind": "text", "content": "..."}]}
COMPARISON = {"type": "comparison", "purpose": "理解差异",
              "items": [{"title": "Default", "points": ["读放行"]},
                        {"title": "Bypass", "points": ["全部放行"]}]}
CODE = {"type": "code", "purpose": "理解实现", "language": "python",
        "snippet": "permission=bypassPermissions()", "highlight": ["bypassPermissions"]}
FLOW = {"type": "flow", "purpose": "理解关系",
        "nodes": [{"id": "m", "label": "Material"}, {"id": "s", "label": "Script"}],
        "edges": [{"from": "m", "to": "s", "label": "生成"}]}
TIMELINE = {"type": "timeline", "purpose": "理解时间变化",
            "entries": [{"at": "v1", "label": "失败", "detail": "..."}]}
SUMMARY = {"type": "summary", "purpose": "形成记忆", "points": ["要点一", "要点二", "要点三"]}


@pytest.mark.parametrize("data", [STATEMENT, COMPARISON, CODE, FLOW, TIMELINE, SUMMARY])
def test_six_types_parse(data):
    scene = parse_scene(data)
    assert scene.type == data["type"]


def test_unknown_type_rejected():
    with pytest.raises(ValidationError):
        parse_scene({"type": "github_repository", "purpose": "内容领域污染"})


def test_layout_field_rejected():
    """Anti-pattern：布局字段（x/y/columns）→ schema 拒绝。"""
    bad = {**STATEMENT, "content": {"x": 10, "y": 20}}
    with pytest.raises(ValidationError):
        parse_scene(bad)


def test_animation_field_rejected():
    bad = {**STATEMENT, "enter": "fade-up", "duration_ms": 500}
    with pytest.raises(ValidationError):
        parse_scene(bad)


def test_custom_html_escape_hatch_rejected():
    """最高禁令：custom_html 逃生口。"""
    bad = {**CODE, "custom_html": "<div>raw</div>"}
    with pytest.raises(ValidationError):
        parse_scene(bad)


def test_comparison_items_bounds():
    with pytest.raises(ValidationError):
        parse_scene({"type": "comparison", "purpose": "x", "items": [{"title": "only"}]})
    with pytest.raises(ValidationError):
        parse_scene({"type": "comparison", "purpose": "x",
                     "items": [{"title": f"c{i}"} for i in range(5)]})


def test_registry_kind_whitelist():
    """kind 是第二道封闭闸门：flow 不允许 code 元素。"""
    flow_with_code = {**FLOW, "body": [{"kind": "code", "content": "x"}]}
    scene = parse_scene(flow_with_code)  # schema 允许（kind 全局 union）
    violations = registry_violations(scene)
    assert violations and "flow" in violations[0]


def test_registry_clean_scene_no_violation():
    assert registry_violations(parse_scene(STATEMENT)) == []


def test_capability_registry_coverage():
    assert set(CAPABILITY_REGISTRY) == {"statement", "comparison", "code", "flow",
                                        "timeline", "summary"}


def test_reference_source_allows_pending():
    """reference 指向素材；source 缺失（pending）不阻塞（A-001）。"""
    scene = parse_scene({**STATEMENT,
                         "body": [{"kind": "reference", "source": "material/image01"}]})
    assert scene.body[0].source == "material/image01"


def test_semantic_highlight_no_emphasis():
    """Semantic Highlight：只声明突出哪个，不设 emphasis 等级。"""
    scene = parse_scene(CODE)
    assert scene.highlight == ["bypassPermissions"]
    with pytest.raises(ValidationError):
        parse_scene({**CODE, "highlight": [{"token": "x", "emphasis": 3}]})
