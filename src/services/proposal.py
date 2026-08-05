"""Proposal 生命周期（P3 Step 1）— ProposalService 只管理生命周期，副作用归领域 handler。

边界（C-021/C-022）：
- Proposal 由 Session Runtime 管理（pending_proposals 承载于 session/snapshot.json），
  不进入 Artifact Storage；M1 不建立独立 Proposal Store（避免双源）
- ProposalService 只管 created/proposed/accepted/rejected/discarded 转移与待决查询
- 副作用（apply outline / update script）由领域 Approval Handler 负责，
  禁止单一 accept_proposal + type 分支（Proposal 不得变成 Workflow Engine）
"""

import json
import time
from pathlib import Path

STATUSES = ("created", "proposed", "accepted", "rejected", "discarded")
SNAPSHOT_FILE = "session/snapshot.json"


class ProposalService:
    """会话级 Proposal 承载：session/snapshot.json 的 pending_proposals 字段（C-021）。"""

    def __init__(self, workspace_dir: str):
        self.root = Path(workspace_dir)

    def _snapshot(self) -> dict:
        p = self.root / SNAPSHOT_FILE
        if not p.exists():
            return {"session_id": f"s_{int(time.time())}", "pending_proposals": []}
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {"session_id": f"s_{int(time.time())}", "pending_proposals": []}

    def _save(self, snap: dict) -> None:
        p = self.root / SNAPSHOT_FILE
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")

    def create(self, proposal: dict) -> str:
        """登记提案（status → proposed），同 id 覆盖（幂等）。

        C-034 字段规范化：decision_origin / significance / execution_policy
        缺省补齐（提案类默认 Human 决策 + require_review——Phase 3 无
        auto_apply 提案，结构就位）。
        """
        snap = self._snapshot()
        normalized = {**proposal,
                      "status": "proposed",
                      "decision_origin": proposal.get("decision_origin", "human"),
                      "significance": proposal.get("significance", "medium"),
                      "execution_policy": proposal.get("execution_policy", "require_review")}
        pending = [p for p in snap.get("pending_proposals", [])
                   if p.get("proposal_id") != proposal["proposal_id"]]
        pending.append(normalized)
        snap["pending_proposals"] = pending
        self._save(snap)
        return proposal["proposal_id"]

    def get(self, proposal_id: str) -> dict:
        for p in self._snapshot().get("pending_proposals", []):
            if p["proposal_id"] == proposal_id:
                return p
        raise KeyError(f"未知提案: {proposal_id}（先创建）")

    def transition(self, proposal_id: str, status: str) -> dict:
        """状态转移：created/proposed → accepted/rejected/discarded（accepted 不可再转）。

        accepted → 写 decision_log（C-035 统一入口：所有 accept 路径汇聚）。
        """
        if status not in STATUSES:
            raise ValueError(f"非法状态: {status}")
        snap = self._snapshot()
        for p in snap.get("pending_proposals", []):
            if p["proposal_id"] == proposal_id:
                if p["status"] == "accepted":
                    raise ValueError(f"提案已接受，不可再转移: {proposal_id}")
                p["status"] = status
                self._save(snap)
                if status == "accepted":
                    from src.services import decision_log
                    decision_log.append(self.root, proposal=proposal_id,
                                        origin=p.get("decision_origin", "human"))
                return p
        raise KeyError(f"未知提案: {proposal_id}")

    def get_pending(self) -> list[dict]:
        """待决提案（created/proposed）——投影恢复源（G-06 处置）。"""
        return [p for p in self._snapshot().get("pending_proposals", [])
                if p["status"] in ("created", "proposed")]


# ── 领域 Approval Handler（副作用归领域，不 type 分支） ─────────────────────


def accept_outline_proposal(store, svc: ProposalService, proposal_id: str) -> dict:
    """Accept Creation Proposal：transition + outline 资产创建（UserWorkflow 3.3）。

    同一批大纲提案中接受一个 → 其余 discarded（不产生资产）。
    """
    prop = svc.get(proposal_id)
    if prop["type"] != "creation" or prop["target"].get("artifact_id") != "outline":
        raise ValueError(f"非大纲提案: {proposal_id}")
    from src.services.outline import apply_outline
    v = apply_outline(store, prop["payload"])
    svc.transition(proposal_id, "accepted")
    # 同批其他大纲提案（同 target 无 step_id）→ discarded
    for p in svc.get_pending():
        if p["type"] == "creation" and p["proposal_id"] != proposal_id \
                and p["target"].get("artifact_id") == "outline":
            svc.transition(p["proposal_id"], "discarded")
    return {"proposal_id": proposal_id, "status": "accepted", "version": v}


def reject_proposal(svc: ProposalService, proposal_id: str, reason: str = "") -> dict:
    """Reject：不产生变更，可附理由（UserWorkflow 4.4；理由进会话上下文）。"""
    svc.transition(proposal_id, "rejected")
    return {"proposal_id": proposal_id, "status": "rejected", "reason": reason}


def accept_modification_proposal(store, svc: ProposalService, proposal_id: str) -> dict:
    """Accept Modification Proposal（C-083）：候选落盘（script.json 新版本，
    v1 immutable——ArtifactStore 版本化）+ transition。返回 regenerate 信号。"""
    prop = svc.get(proposal_id)
    if prop["type"] != "modification":
        raise ValueError(f"非 modification 提案: {proposal_id}")
    from src.modules.modification import apply_candidate
    v = apply_candidate(store, prop["payload"])
    svc.transition(proposal_id, "accepted")
    return {"proposal_id": proposal_id, "status": "accepted", "version": v,
            "regenerate": True}
