"""Consistency Check 规则单测 — A-010 Phase 3（确定性规则，无评分）。"""

from src.models.narrative_ir import ChapterIR, NarrativeNode, ProjectIR
from src.modules.consistency_check import check_consistency


def _ir(nodes) -> ProjectIR:
    return ProjectIR(title="t", chapters=[ChapterIR(id="ch_01", title="c", nodes=nodes)])


def _node(nid="n_001", hook="", narration="", purpose="p") -> NarrativeNode:
    return NarrativeNode(id=nid, chapter_id="ch_01", purpose=purpose,
                         narration_text=narration, hook=hook)


def _preset(**narrative) -> dict:
    data = {
        "audience_level": "beginner", "tone": "clear", "pacing": "medium",
        "hook_strategy": "problem_first", "information_density": "medium",
        "sentence_style": "medium", "analogy": True, "example_frequency": "medium",
    }
    data.update(narrative)
    return {"narrative_direction": data}


# ── R1 hook_opening ─────────────────────────────────────────

def test_none_strategy_with_hook_conflicts():
    ir = _ir([_node(hook="你有没有想过这个问题？")])
    f = check_consistency(ir, _preset(hook_strategy="none"))
    assert len(f) == 1 and f[0]["rule"] == "hook_opening"
    assert "none" in f[0]["message"]


def test_none_strategy_without_hook_ok():
    ir = _ir([_node(hook="")])
    assert check_consistency(ir, _preset(hook_strategy="none")) == []


def test_strategy_without_hook_conflicts():
    ir = _ir([_node(hook="")])
    f = check_consistency(ir, _preset(hook_strategy="problem_first"))
    assert len(f) == 1 and "无开场钩子" in f[0]["message"]


def test_matching_hook_ok():
    ir = _ir([_node(hook="你有没有遇到过权限问题？")])
    assert check_consistency(ir, _preset(hook_strategy="problem_first")) == []


def test_mismatched_hook_type_conflicts():
    """question 型钩子配 story_first → 类型不符（marker 确定性检查）。"""
    ir = _ir([_node(hook="你知道有几种模式吗？")])
    f = check_consistency(ir, _preset(hook_strategy="story_first"))
    assert len(f) == 1 and "类型不符" in f[0]["message"]


def test_question_strategy_matches_question_hook():
    ir = _ir([_node(hook="你知道有几种模式吗？")])
    assert check_consistency(ir, _preset(hook_strategy="question_first")) == []


def test_story_opening_with_story_marker_ok():
    """故事开场（场景化叙述）应命中 story marker——防误报。"""
    ir = _ir([_node(hook="你刚把项目交给它，它突然停下来弹出一行字。")])
    assert check_consistency(ir, _preset(hook_strategy="story_first")) == []


# ── R2 sentence_length ──────────────────────────────────────

def test_short_style_with_long_sentence_conflicts():
    long = "这句话非常长，从头到尾一口气讲了超过四十个字符的内容，读起来会很累，观众根本跟不上。"
    ir = _ir([_node(narration=long)])
    f = check_consistency(ir, _preset(sentence_style="short", hook_strategy="none"))
    assert len(f) == 1 and f[0]["rule"] == "sentence_length"


def test_short_style_with_short_sentences_ok():
    ir = _ir([_node(narration="短句。又一个短句。")])
    assert check_consistency(ir, _preset(sentence_style="short", hook_strategy="none")) == []


def test_medium_style_ignores_length():
    long = "这句话非常长，从头到尾一口气讲了超过四十个字符的内容，读起来会很累，观众根本跟不上。"
    ir = _ir([_node(narration=long)])
    assert check_consistency(ir, _preset(sentence_style="medium", hook_strategy="none")) == []


# ── R3 analogy ──────────────────────────────────────────────

def test_no_analogy_with_analogy_marker_conflicts():
    ir = _ir([_node(narration="权限模式就像一道门，控制着访问。")])
    f = check_consistency(ir, _preset(analogy=False, hook_strategy="none"))
    assert len(f) == 1 and f[0]["rule"] == "analogy"


def test_analogy_true_allows_markers():
    ir = _ir([_node(narration="权限模式就像一道门。")])
    assert check_consistency(ir, _preset(analogy=True, hook_strategy="none")) == []


def test_no_preset_no_findings():
    ir = _ir([_node(hook="你有没有想过这个问题？")])
    assert check_consistency(ir, None) == []
    assert check_consistency(ir, {}) == []
