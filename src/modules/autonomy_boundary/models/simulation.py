"""Simulation — M10-03 Safe Automation Sandbox 契约（A-039/C-073）。

C-073 冻结：自动执行不直接进入生产——Agent → Simulation → Diff →
Human Approval → Production Runtime（Terraform plan / GH Actions
dry-run 类比）。

SimulationResult 只承载描述性 Diff（预期效果），结构性禁止
apply/execute/approved——Simulation 不执行任何 run_*（hash
invariant）；Human Approval 走既有 M7-04 治理链。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SIMULATION_VERSION = "0.1"


class SimulationRequest(BaseModel):
    """Simulation 请求（读请求——请求本身不产生任何变更）。"""

    model_config = ConfigDict(extra="forbid")

    capability: str = Field(min_length=1)
    target: str = Field(min_length=1)
    requested_by: Literal["user", "agent"] = "agent"


class SimulationDiff(BaseModel):
    """单步预期效果（描述性预览——未执行，expected_effect 是推演）。"""

    model_config = ConfigDict(extra="forbid")

    target: str = Field(min_length=1)
    action: str = Field(min_length=1)
    expected_effect: str = Field(min_length=1)


class SimulationResult(BaseModel):
    """Sandbox 产物（禁 apply/execute/approved——F3 不执行）。"""

    model_config = ConfigDict(extra="forbid")

    simulation_version: Literal["0.1"] = SIMULATION_VERSION
    simulation_id: str = Field(min_length=1)
    capability: str = Field(min_length=1)
    target: str = Field(min_length=1)
    requested_by: Literal["user", "agent"]
    diff: list[SimulationDiff] = Field(default_factory=list)
    status: Literal["simulated"] = "simulated"
