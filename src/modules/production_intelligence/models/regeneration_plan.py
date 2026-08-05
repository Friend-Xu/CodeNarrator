"""RegenerationPlan v0.1 — 生产恢复建议图（M7-03，A-032/C-059）。

C-059 冻结语义：
- Plan 不拥有执行权（C-059 ①）——只描述"如何恢复生产状态"，
  永不执行恢复（核心一句）
- Plan 不创建新 Runtime（C-059 ②）——只引用已有 run_* 能力
- Plan 不判断质量（C-059 ⑥）——reason 只描述生产依赖变化
- 状态 Literal["generated","reviewed","dismissed"]（C-059 ⑦）——
  无 approved（执行批准属 M7-04 ExecutionApproval）；结构性禁止
  approvedBy/approvedAt（F5）
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PLAN_VERSION = "0.1"

PLAN_STATUSES = ("generated", "reviewed", "dismissed")


class PlanSource(BaseModel):
    """计划来源（"如果这个版本变化，如何恢复生产"）。"""

    model_config = ConfigDict(extra="forbid")

    artifact: str = Field(min_length=1)
    version: str = Field(min_length=1)


class PlanStep(BaseModel):
    """恢复步骤（引用既有 capability，非新 runtime）。"""

    model_config = ConfigDict(extra="forbid")

    order: int = Field(ge=1)
    action: str = Field(min_length=1)
    target: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class RegenerationPlan(BaseModel):
    """生产恢复建议图（execution preview；不执行/不批准/不修改）。"""

    model_config = ConfigDict(extra="forbid")

    plan_version: Literal["0.1"] = PLAN_VERSION
    source: PlanSource
    impact_report_ref: str = Field(min_length=1)
    steps: list[PlanStep]
    status: Literal["generated", "reviewed", "dismissed"] = "generated"
