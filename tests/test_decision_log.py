"""M3 Phase 3 验收 — Decision Provenance Log + Proposal 字段规范化。

C-035：accept 写 decision_log.jsonl（append-only provenance ledger）；
双向 referential integrity（每条 log.proposal 可回溯提案）。
C-034：create 规范化 decision_origin / significance / execution_policy。
"""

import json

from src.core.artifacts import ArtifactStore
from src.services import decision_log
from src.services.proposal import ProposalService


def _mk_svc(tmp_path):
    store = ArtifactStore(str(tmp_path / "ws"))
    return store, ProposalService(str(store.root))


def _mk_proposal(svc, pid="p001", **kw):
    return svc.create({"proposal_id": pid, "type": "creation",
                       "target": {"artifact_id": "scene", "step_id": "n_001"},
                       "change_summary": "s", **kw})


def test_accept_writes_decision_log(tmp_path):
    """C-035：transition(accepted) → decision_log 条目（统一写点）。"""
    store, svc = _mk_svc(tmp_path)
    _mk_proposal(svc)
    svc.transition("p001", "accepted")
    entries = decision_log.recent(store.root)
    assert len(entries) == 1
    e = entries[0]
    assert e["proposal"] == "p001" and e["action"] == "accepted"
    assert e["origin"] == "human"  # 规范化默认
    # 双向完整性：log.proposal 可回溯提案
    assert svc.get(e["proposal"])["status"] == "accepted"


def test_decision_log_append_only(tmp_path):
    """append-only：多次 accept 追加不覆盖（新在前）。"""
    store, svc = _mk_svc(tmp_path)
    _mk_proposal(svc, "p1")
    _mk_proposal(svc, "p2")
    svc.transition("p1", "accepted")
    svc.transition("p2", "accepted")
    entries = decision_log.recent(store.root)
    assert len(entries) == 2
    assert entries[0]["proposal"] == "p2"  # 新在前
    p = store.root / "session" / "decision_log.jsonl"
    assert len(p.read_text(encoding="utf-8").splitlines()) == 2  # 无覆盖


def test_reject_not_logged(tmp_path):
    """只记录 accepted——reject 不产生决策记录（历史决策结果非创作输入）。"""
    store, svc = _mk_svc(tmp_path)
    _mk_proposal(svc)
    svc.transition("p001", "rejected")
    assert decision_log.recent(store.root) == []


def test_recent_limits(tmp_path):
    store, svc = _mk_svc(tmp_path)
    for i in range(5):
        _mk_proposal(svc, f"p{i}")
        svc.transition(f"p{i}", "accepted")
    assert len(decision_log.recent(store.root, n=3)) == 3
    assert decision_log.recent(store.root, n=3)[0]["proposal"] == "p4"


def test_create_normalizes_fields(tmp_path):
    """C-034：缺省补齐（human / medium / require_review）；显式值保留。"""
    store, svc = _mk_svc(tmp_path)
    _mk_proposal(svc, "p1")
    _mk_proposal(svc, "p2", decision_origin="system_default",
                 significance="high", execution_policy="auto_apply")
    assert svc.get("p1")["decision_origin"] == "human"
    assert svc.get("p1")["significance"] == "medium"
    assert svc.get("p1")["execution_policy"] == "require_review"
    assert svc.get("p2")["decision_origin"] == "system_default"
    assert svc.get("p2")["execution_policy"] == "auto_apply"
    assert svc.get("p2")["significance"] == "high"


def test_review_queue_projection_shape(tmp_path):
    """C-034 三区域：required（require_review 提案）/ suggested（auto_apply
    medium）/ history（log 最近 N 条）。"""
    store, svc = _mk_svc(tmp_path)
    _mk_proposal(svc, "p1")  # 默认 require_review
    _mk_proposal(svc, "p2", execution_policy="auto_apply", significance="medium")
    q = {
        "required_review": [p for p in svc.get_pending()
                            if p.get("execution_policy", "require_review") == "require_review"],
        "suggested_review": [p for p in svc.get_pending()
                             if p.get("execution_policy") == "auto_apply"
                             and p.get("significance") == "medium"],
        "decision_history": decision_log.recent(store.root),
    }
    assert [p["proposal_id"] for p in q["required_review"]] == ["p1"]
    assert [p["proposal_id"] for p in q["suggested_review"]] == ["p2"]
    assert q["decision_history"] == []
