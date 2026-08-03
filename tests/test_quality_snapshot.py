"""services/quality.py 单测 — QualitySnapshot projection（M2 Commit 5）。

验收冻结 Case：Q-001 快照创建 / Q-002 Artifact 不污染 / Q-003 Quality 不阻断 /
Q-004 UI 投影。C-020：Quality = observation，不是 authority——无 score/level/blocking。
"""

import json
import pytest

from src.core.artifacts import ArtifactStore
from src.core.models import QualitySnapshot
from src.services import quality
from src.services.quality import evaluate, quality_view


def _mk_script(tmp_path):
    store = ArtifactStore(str(tmp_path / "ws"))
    store.write("script", {
        "title": "t", "chapters": [{
            "id": "c1", "title": "c", "purpose": "p", "duration_sec": 30,
            "steps": [{"id": "n_001",
                       "purpose": {"intent": "explain", "key_message": "k"},
                       "narration": "使用 MCP 协议连接外部工具",
                       "duration_sec": 8, "visual_hint": "卡片"}]}]})
    return store


def _mk_knowledge(tmp_path):
    store = _mk_script(tmp_path)
    store.write("knowledge", {"facts": [
        {"statement": "Claude Code 提供六种权限模式", "source": "material"},
        {"statement": "Plan 模式完全只读", "source": "material"}]})
    return store


# ── Q-001 Snapshot 创建 ─────────────────────────────────

def test_q001_snapshot_created(tmp_path):
    store = _mk_script(tmp_path)
    snap = evaluate(store, "script")

    assert snap["snapshot_id"] == "qs_001"
    assert snap["belongs_to"] == {"artifact_id": "script", "artifact_version": 1}
    assert snap["policy"] == "constraint_check"
    assert isinstance(snap["checked_at"], str)
    # 归档文件存在（不可变追加）
    p = store.root / "quality" / "archive" / "qs_001.json"
    assert p.exists()
    assert json.loads(p.read_text(encoding="utf-8"))["snapshot_id"] == "qs_001"
    # checks 是确定性检查结果（observation），warnings 为 human-readable 汇总
    assert snap["checks"]
    assert all(c["result"] in ("pass", "warn", "fail", "checked") for c in snap["checks"])
    assert isinstance(snap["warnings"], list)


def test_q001_contract_forbid_extra_fields(tmp_path):
    store = _mk_script(tmp_path)
    snap = evaluate(store, "script")
    m = QualitySnapshot.model_validate(snap)  # extra=forbid：模型即契约
    assert m.belongs_to["artifact_id"] == "script"
    with pytest.raises(Exception):
        QualitySnapshot.model_validate({**snap, "score": 87})


def test_q001_entity_check_without_knowledge_checked(tmp_path):
    """无 knowledge → entity_integrity = checked（不虚假自动化 NO_INVENTED_CONTENT）。"""
    store = _mk_script(tmp_path)
    snap = evaluate(store, "script")
    entity = next(c for c in snap["checks"] if c["type"] == "entity_integrity")
    assert entity["result"] == "checked"
    assert "不虚假自动化" in entity["detail"]


def test_q001_entity_check_observes_missing_terms(tmp_path):
    """有 knowledge → 材料术语缺失被观察（fail 是 observation，非阻断）。"""
    store = _mk_knowledge(tmp_path)
    snap = evaluate(store, "script")
    entity = next(c for c in snap["checks"] if c["type"] == "entity_integrity")
    assert entity["result"] == "fail"
    assert "材料术语未进脚本" in entity["detail"]


# ── Q-002 Artifact 不污染 ────────────────────────────────

def test_q002_artifact_not_polluted(tmp_path):
    store = _mk_script(tmp_path)
    evaluate(store, "script")
    doc = store.read("script")
    assert "quality" not in doc
    assert "quality_status" not in doc
    assert "checks" not in doc
    assert doc["content"]["chapters"][0]["steps"][0]["narration"]  # content 未动


# ── Q-003 Quality 不阻断 ─────────────────────────────────

def test_q003_warning_does_not_block_apply(tmp_path):
    """红线：快照含 warning/fail → 提案仍可由 Human 接受（C-020 唯一裁决）。"""
    store = _mk_knowledge(tmp_path)
    snap = evaluate(store, "script")
    assert snap["warnings"]  # 有观察问题（entity 未覆盖）

    from src.services import script
    from src.services.proposal import ProposalService
    prop = script.propose_revision(store, "n_001", "narration", "MCP 协议连接外部工具",
                                   payload={"old_value": "使用 MCP 协议连接外部工具",
                                            "new_value": "MCP 协议连接外部工具"})
    ProposalService(str(store.root)).create(prop)
    v = script.apply_revision(store, "n_001", "narration", "MCP 协议连接外部工具")
    assert v == 2  # 允许 script v2 创建


# ── Q-004 UI 投影 ────────────────────────────────────────

def test_q004_projection_observation_only(tmp_path):
    store = _mk_knowledge(tmp_path)
    evaluate(store, "script")
    view = quality_view(store)
    assert view["artifact_id"] == "script" and view["artifact_version"] == 1
    assert view["warning_count"] == len(view["warnings"]) >= 1
    # 投影只暴露 observation：无 score / level / blocking（防伪权威）
    assert "score" not in view
    assert "level" not in view
    assert "blocking" not in view


def test_q004_no_snapshot_returns_none(tmp_path):
    store = _mk_script(tmp_path)
    assert quality_view(store) is None


# ── 快照不可变追加（M2-Quality-Layer-Spec Case Q2）────────

def test_snapshot_immutable_append(tmp_path):
    store = _mk_script(tmp_path)
    s1 = evaluate(store, "script")
    s2 = evaluate(store, "script")  # 同版本重复评估 → 追加新快照，不覆盖
    assert s2["snapshot_id"] == "qs_002" and s1["snapshot_id"] == "qs_001"
    assert (store.root / "quality" / "archive" / "qs_001.json").exists()
    assert (store.root / "quality" / "archive" / "qs_002.json").exists()
    cur = json.loads((store.root / "quality" / "current.json").read_text(encoding="utf-8"))
    assert cur["snapshot_id"] == "qs_002"  # current = 最新视图


def test_evaluate_missing_artifact(tmp_path):
    store = _mk_script(tmp_path)
    with pytest.raises(RuntimeError, match="资产不存在"):
        evaluate(store, "scene")
