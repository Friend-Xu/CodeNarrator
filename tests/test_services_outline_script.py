"""services/outline.py + services/script.py 单测 — 大纲提案 + 初稿 + 步级改写循环。"""

import pytest

from src.core.artifacts import ArtifactStore
from src.services import materialize, outline, script


def _store_with_outline(tmp_path):
    store = ArtifactStore(str(tmp_path / "ws"))
    p = tmp_path / "a.md"
    p.write_text("# 权限模式\n\n六种模式控制 Agent 访问。", encoding="utf-8")
    materialize.collect(str(p), store)
    outlines = outline.propose_outlines(store, target_sec=180)
    outline.select_outline(store, outlines[0]["outline"])
    return store, outlines


def test_propose_three_versions(tmp_path):
    store, outlines = _store_with_outline(tmp_path)
    assert len(outlines) == 3
    assert [o["version_label"] for o in outlines] == ["方案 A", "方案 B", "方案 C"]
    # 时长守恒：各版总时长 = 目标时长
    for o in outlines:
        assert sum(c["duration_sec"] for c in o["outline"]["chapters"]) == 180


def test_select_outline_links_knowledge_version(tmp_path):
    store, outlines = _store_with_outline(tmp_path)
    oc = store.read("outline")
    assert oc["generated_from"][0]["artifact"] == "knowledge"
    assert oc["generated_from"][0]["version"] == 1


def test_write_script_from_outline(tmp_path):
    store, _ = _store_with_outline(tmp_path)
    v = script.write_script(store)
    assert v == 1
    sc = store.read("script")
    assert sc["generated_from"] == [{"artifact": "outline", "version": 1}]
    step = sc["content"]["chapters"][0]["steps"][0]
    assert step["id"].startswith("n_") and step["narration"] and step["duration_sec"] > 0


def test_impact_analysis_field_mapping():
    assert script.impact_analysis("n_001", "narration") == ["scene", "audio", "subtitle"]
    assert script.impact_analysis("n_001", "visual_hint") == ["scene"]
    assert script.impact_analysis("n_001", "duration_sec") == ["timeline"]
    with pytest.raises(ValueError):
        script.impact_analysis("n_001", "purpose")  # M1 无意图级修改


def test_propose_then_apply_revision_only_affects_downstream(tmp_path):
    """Revision Cost：单步反馈 → 只重生成该步下游，material/knowledge/outline 不变。"""
    store, _ = _store_with_outline(tmp_path)
    script.write_script(store)
    scene_ver = store.write("scene", {"type": "statement", "body": []},
                            generated_from=[{"artifact": "script", "version": 1}])
    assert scene_ver == 1

    prop = script.propose_revision(store, "n_001", "narration", "更口语化一点")
    assert prop["impact_set"] == ["scene", "audio", "subtitle"]

    script.apply_revision(store, "n_001", "narration", "更口语化一点")
    assert store.current_version("script") == 2
    assert store.is_stale("scene")  # scene 因 script v2 而 stale
    # 无关资产版本全部不变
    for a in ("material", "knowledge", "outline"):
        assert store.current_version(a) == 1, f"{a} 不应被重生成"


def test_revision_unknown_step_rejected(tmp_path):
    store, _ = _store_with_outline(tmp_path)
    script.write_script(store)
    with pytest.raises(KeyError):
        script.apply_revision(store, "n_999", "narration", "x")
    with pytest.raises(ValueError):
        script.apply_revision(store, "n_001", "purpose", "x")
