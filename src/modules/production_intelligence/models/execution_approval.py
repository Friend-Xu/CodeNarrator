"""ExecutionApproval v0.1 — 生产恢复的人工授权（M7-04，A-033/C-060）。

C-060 冻结语义：
- Approval 不是 Plan 状态（C-060 ①）——治理事件，独立生命周期，
  不污染 RegenerationPlan.status
- approved_by 结构性 Literal["user"]（C-060 ②/F3——禁 approved_by
  "ai"，执行权永远属于用户）
- Approval 只授权，不执行（C-060 ③）——无 execute/run/apply 方法；
  执行由 Approval Event → Existing Runtime 完成
- 状态 Literal[pending, approved, rejected, expired]（C-060 ②）
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

APPROVAL_STATUSES = ("pending", "approved", "rejected", "expired")


class ApprovalPlanRef(BaseModel):
    """被授权的 Plan 引用（plan_id + schema 版本锚点）。"""

    model_config = ConfigDict(extra="forbid")

    plan_id: str = Field(min_length=1)
    plan_version: str = Field(min_length=1)


class ApprovedAction(BaseModel):
    """授权执行的恢复动作（引用既有 runtime，target_version = 审批
    时点的目标 artifact 版本锚点——审批基于该版本事实）。"""

    model_config = ConfigDict(extra="forbid")

    artifact_type: str = Field(min_length=1)
    action: str = Field(min_length=1)
    target_version: str = Field(min_length=1)


class ExecutionApproval(BaseModel):
    """人工授权的执行请求（治理事件记录；本身不执行任何东西）。"""

    model_config = ConfigDict(extra="forbid")

    plan_ref: ApprovalPlanRef
    approved_actions: list[ApprovedAction]
    approved_by: Literal["user"]
    created_at: str = Field(min_length=1)
    status: Literal["pending", "approved", "rejected", "expired"] = "pending"
