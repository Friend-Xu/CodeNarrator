"""Execution Approval 服务（M7-04，A-033/C-060）— 人工授权，不创造执行系统。

- create_approval：plan → pending ExecutionApproval（F1：只写
  runtime/approvals/，不修改任何生产 Artifact）
- approve_execution：pending → approved（F2 stale 校验：plan 基于
  旧 Artifact Graph → reject）→ 事件 ExecutionApproved → 触发
  既有 run_*（F4：不创造新执行引擎）→ 事件 RenderStarted /
  RenderCompleted（F5：Runtime 执行事件与 Approval 事件分离）
- reject_approval：pending → rejected（不产生任何变更）
- approval 是治理事件记录（C-060 ①）：不污染 RegenerationPlan.status
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from src.core.artifacts import ArtifactStore
from src.modules.production_intelligence.models.execution_approval import (
    ApprovedAction,
    ApprovalPlanRef,
    ExecutionApproval,
)


def _approvals_dir(store: ArtifactStore):
    d = store.root / "runtime" / "approvals"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _next_approval_id(approvals_dir) -> str:
    n = len(list(approvals_dir.glob("approval_*.json")))
    return f"approval_{n + 1:03d}"


def _version_of(store: ArtifactStore, aid: str) -> str:
    doc = store.read(aid)
    return f"v{doc['version']}" if doc else ""


def _load_plan(store: ArtifactStore, plan_id: str) -> dict:
    p = store.root / "runtime" / "regeneration_plans" / f"{plan_id}.json"
    if not p.exists():
        raise ValueError(f"plan 不存在: {plan_id}")
    return json.loads(p.read_text(encoding="utf-8"))


def _load_approval(store: ArtifactStore, approval_id: str) -> tuple[dict, object]:
    p = store.root / "runtime" / "approvals" / f"{approval_id}.json"
    if not p.exists():
        raise ValueError(f"approval 不存在: {approval_id}")
    return json.loads(p.read_text(encoding="utf-8")), p


def create_approval(workspace_dir: str, plan_id: str) -> dict:
    """plan → pending ExecutionApproval（只授权不执行，F1）。"""
    store = ArtifactStore(workspace_dir)
    plan = _load_plan(store, plan_id)
    approval = ExecutionApproval(
        plan_ref=ApprovalPlanRef(plan_id=plan_id,
                                 plan_version=plan["plan_version"]),
        approved_actions=[ApprovedAction(
            artifact_type=s["target"], action=s["action"],
            target_version=_version_of(store, s["target"]),
        ) for s in plan["steps"]],
        approved_by="user",
        created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        status="pending",
    )
    out_dir = _approvals_dir(store)
    aid = _next_approval_id(out_dir)
    (out_dir / f"{aid}.json").write_text(
        json.dumps(approval.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8")
    return approval.model_dump() | {"approval_id": aid}


def _source_version_of(store: ArtifactStore, plan: dict) -> tuple[str, int]:
    """plan 的 source 版本锚点（生成时的事实）→ (artifact, version int)。"""
    src = plan["source"]
    return src["artifact"], int(src["version"].lstrip("v"))


def approve_execution(workspace_dir: str, approval_id: str) -> dict:
    """pending → approved（stale 校验）→ ExecutionApproved → 触发 run_*。"""
    from src.modules.script_pipeline import ScriptWorkspace
    from src.ui.events import emit

    store = ArtifactStore(workspace_dir)
    doc, path = _load_approval(store, approval_id)
    if doc["status"] != "pending":
        raise ValueError(f"approval 非 pending: {doc['status']}")
    plan = _load_plan(store, doc["plan_ref"]["plan_id"])

    # F2：Plan stale 校验——plan 基于旧 Artifact Graph → reject
    src_artifact, src_version = _source_version_of(store, plan)
    if store.current_version(src_artifact) > src_version:
        doc["status"] = "rejected"
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=2),
                        encoding="utf-8")
        raise ValueError(
            f"stale approval rejected: plan 基于 {src_artifact} "
            f"v{src_version}，当前 v{store.current_version(src_artifact)}")

    doc["status"] = "approved"
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    emit("ExecutionApproved", {"approval_id": approval_id,
                               "plan_id": doc["plan_ref"]["plan_id"],
                               "actions": len(doc["approved_actions"])})

    # F4：Approval Event → Existing Runtime（拓扑序 = plan.steps 序）
    ws = ScriptWorkspace(workspace_dir)
    runners = {
        "run_audio": lambda: ws.run_audio(),
        "run_timeline": lambda: ws.run_timeline(),
        "run_render_execution": lambda: ws.run_render_execution(),
        "run_final_composition": lambda: ws.run_final_composition(),
    }
    executed, skipped = [], []
    for step in plan["steps"]:
        action = step["action"]
        if action not in runners:
            # unknown_capability（C-059 F3：不伪造 runtime）——跳过
            skipped.append({"target": step["target"], "action": action})
            continue
        emit("RenderStarted", {"action": action,
                               "target": step["target"]})
        runners[action]()
        emit("RenderCompleted", {"action": action,
                                 "target": step["target"]})
        executed.append({"target": step["target"], "action": action})
    return {"approval_id": approval_id, "status": "approved",
            "executed": executed, "skipped": skipped}


def reject_approval(workspace_dir: str, approval_id: str) -> dict:
    """pending → rejected（不产生任何变更）。"""
    store = ArtifactStore(workspace_dir)
    doc, path = _load_approval(store, approval_id)
    if doc["status"] != "pending":
        raise ValueError(f"approval 非 pending: {doc['status']}")
    doc["status"] = "rejected"
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    return {"approval_id": approval_id, "status": "rejected"}


def list_approvals(workspace_dir: str) -> list[dict]:
    """已归档 approval 只读投影（文件名序）。"""
    store = ArtifactStore(workspace_dir)
    out_dir = _approvals_dir(store)
    out = []
    for p in sorted(out_dir.glob("approval_*.json")):
        doc = json.loads(p.read_text(encoding="utf-8"))
        doc["approval_id"] = p.stem
        out.append(doc)
    return out
