"""AgentContext v0.1 — Agent 可消费的治理世界视图（M8-01，A-035/C-062）。

C-062 冻结语义：
- Context 是 Projection，不是存储（C-062 ①）——只读视图，不注册
  ArtifactStore；agent_context.json 为 Derived Cache（可删重建）
- 只引用版本，不复制事实（C-062 ③）——所有引用是
  {artifact, version} / id 列表，无内容副本（需要详情重新读取
  Artifact）
- 无行动权限（C-062 ④）——capabilities.related 只说明系统存在
  能力，不是 available_actions（Agent 动作经治理接口）
- 结构性禁止携带动作字段（F6）：timeline_patch / execute /
  approved_by 直接 ValidationError（防 Context 演化成隐藏
  Runtime API）
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CONTEXT_VERSION = "0.1"


class ContextProject(BaseModel):
    """项目标识（workspace 名）。"""

    model_config = ConfigDict(extra="forbid")

    workspace_id: str = Field(min_length=1)


class ContextSourceRef(BaseModel):
    """对派生视图的版本引用（只引用不复制，C-062 ③）。"""

    model_config = ConfigDict(extra="forbid")

    artifact: str = Field(min_length=1)
    version: str = Field(min_length=1)


class SignalsRef(BaseModel):
    """Quality Signal 归档引用（id 列表，非内容副本）。"""

    model_config = ConfigDict(extra="forbid")

    signals_ref: list[str]


class ImpactRef(BaseModel):
    """Impact Report 快照引用。"""

    model_config = ConfigDict(extra="forbid")

    reports_ref: list[str]


class PlansRef(BaseModel):
    """Regeneration Plan 快照引用。"""

    model_config = ConfigDict(extra="forbid")

    plans_ref: list[str]


class CapabilitiesRef(BaseModel):
    """系统存在的能力（related ≠ available_actions，C-062 ④）。"""

    model_config = ConfigDict(extra="forbid")

    related: list[str]


class DecisionLogRef(BaseModel):
    """决策日志最新条目引用（只读，C-062 ⑤）。"""

    model_config = ConfigDict(extra="forbid")

    latest: str


class AgentContext(BaseModel):
    """Agent 可消费的只读上下文（Database View + Read Model 类比）。"""

    model_config = ConfigDict(extra="forbid")

    context_version: Literal["0.1"] = CONTEXT_VERSION
    project: ContextProject
    production_state: ContextSourceRef
    quality: SignalsRef
    impact: ImpactRef
    regeneration: PlansRef
    capabilities: CapabilitiesRef
    decision_log_ref: DecisionLogRef
