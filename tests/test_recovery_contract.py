"""M2 Runtime Contract Verification — Recovery（Commit 2）。

R-001 Proposal Recovery / R-002 MaterialRequest Recovery / R-003 负向。

核心契约（M2-Recovery-Spec）：恢复用户决策上下文，不恢复执行上下文。
重启 = 新建实例从文件系统重读（文件系统是唯一持久状态）。
"""

from src.core.artifacts import ArtifactStore
from src.services.materialize import material_requests, resolve_material_request
from src.services.proposal import ProposalService


def _mk_store(tmp_path):
    return ArtifactStore(str(tmp_path / "ws"))


def _mk_proposal(proposal_id="rev_narration_n_001"):
    return {"proposal_id": proposal_id, "type": "revision",
            "target": {"artifact_id": "script", "step_id": "n_001", "field": "narration"},
            "change_summary": "x", "impact_set": ["scene"],
            "payload": {"old_value": "旧文案", "new_value": "新文案"}}


def test_r001_proposal_recovery_across_restart(tmp_path):
    """R-001：create proposal → 重启（新实例）→ 提案仍在，决策上下文完整。"""
    ws = tmp_path / "ws"
    ProposalService(str(ws)).create(_mk_proposal())

    svc2 = ProposalService(str(ws))  # 模拟重启
    p = svc2.get("rev_narration_n_001")
    assert p["proposal_id"] == "rev_narration_n_001"
    assert p["status"] == "proposed"  # 决策上下文（waiting）
    assert p["payload"] == {"old_value": "旧文案", "new_value": "新文案"}


def test_r002_material_request_recovery_across_restart(tmp_path):
    """R-002：MaterialRequest 决策 → 重启 → 状态保持（open/skipped）。"""
    ws = tmp_path / "ws"
    store = _mk_store(tmp_path)
    store.write("scene", {"type": "statement", "step_id": "n_001",
                          "body": [{"kind": "reference", "source": "material/img",
                                    "content": "截图"}]})
    resolve_material_request(store, "mr_material/img", "skip", note="占位符渲染")

    store2 = ArtifactStore(str(ws))  # 模拟重启
    reqs = material_requests(store2)
    assert reqs[0]["status"] == "skipped"  # 用户决策保持
    assert reqs[0]["annotation"] == "占位符渲染"


def test_r003_no_execution_context_persisted(tmp_path):
    """R-003（负向）：执行上下文不得落盘（Level 3 不恢复）。

    防止未来开发者偷偷恢复 Agent 状态（llm context / reasoning / execution stack）。
    """
    ws = tmp_path / "ws"
    store = _mk_store(tmp_path)
    ProposalService(str(ws)).create(_mk_proposal())  # 产生会话活动
    store.write("script", {"steps": []})

    forbidden = {"agent_context.json", "llm_state.json", "llm_history.json",
                 "execution_stack.json", "candidate_cache.json"}
    files = {p.name for p in ws.rglob("*") if p.is_file()}
    assert not (forbidden & files), f"执行上下文被落盘: {forbidden & files}"
    # 允许落盘的只有：决策上下文（snapshot/material_requests）与资产
    assert (ws / "session" / "snapshot.json").exists()
