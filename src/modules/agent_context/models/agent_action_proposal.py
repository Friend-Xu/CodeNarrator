"""AgentActionProposal v0.1 — Agent 请求进入治理链的入口对象（M8-01，C-063）。

C-063 冻结语义：
- Agent Proposal ≠ Production Proposal——Agent 输出不直接变成
  治理 Proposal（Correction Proposal / Regeneration Plan /
  Execution Approval 是治理层对象，不能被 Agent 直接生成）
- 生命周期: AgentActionProposal → human review → Governance
  Proposal → Runtime
- 结构性禁止（extra="forbid"）:
  - execute: true（Agent 不拥有执行意图）
  - target_artifact + patch（Agent 不直接建议修改事实对象）
  - approved_by（Agent 不能批准）
- M8-01 只冻结形状（生成逻辑属 M8-02 起，LLM 决定后置）
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AGENT_PROPOSAL_VERSION = "0.1"


class AgentActionProposal(BaseModel):
    """Agent 提出的动作建议（必须经 human review 转换为治理 Proposal）。"""

    model_config = ConfigDict(extra="forbid")

    version: Literal["0.1"] = AGENT_PROPOSAL_VERSION
    type: str = Field(min_length=1)
    reason: list[str] = Field(default_factory=list)
    context_ref: dict = Field(default_factory=dict)
    suggested_capability: list[str] = Field(default_factory=list)
