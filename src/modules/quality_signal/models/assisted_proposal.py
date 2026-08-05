"""AssistedCorrectionProposal v0.1 — Quality Signal → Human Review 候选（M6-03，A-028/C-055）。

C-055 冻结语义：
- Proposal 不是 Correction——AssistedProposal 只是候选，链路：
  QualitySignal → AssistedProposal → Human Review → Correction
  Proposal → TimelinePatch（修复生命周期属于 M5，无 confirmed/
  applied/fixed 状态）
- AI 输出 Candidate Change，不输出 Action——结构性禁止
  apply/confidence/recommendation_score（extra="forbid"，
  C-033 延续）
- status 是候选展示状态：generated → accepted_for_review（进入
  M5 Review 流程）→ dismissed（错误建议允许存在，Reject 是正常
  路径，F3）
- 不复用 M5 ProposalService：M5 Proposal = 人已明确想修改什么；
  M6 AssistedProposal = 系统发现可能需要修改（语义不同，C-055 ④）
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ASSISTED_PROPOSAL_VERSION = "0.1"

STATUSES = ("generated", "accepted_for_review", "dismissed")


class AssistedProposalTarget(BaseModel):
    """候选作用对象（生产链既有 id 体系）。"""

    model_config = ConfigDict(extra="forbid")

    artifact_type: str = Field(min_length=1)
    artifact_ref: str = Field(min_length=1)


class AssistedCorrectionProposal(BaseModel):
    """候选修正提案（观察层产物：解释问题，不产生事实修改）。"""

    model_config = ConfigDict(extra="forbid")

    version: Literal["0.1"] = ASSISTED_PROPOSAL_VERSION
    proposal_type: str = Field(min_length=1)
    source_signal: str = Field(min_length=1)
    target: AssistedProposalTarget
    candidate_change: dict = Field(default_factory=dict)
    evidence: dict = Field(default_factory=dict)
    generated_from: dict = Field(default_factory=dict)
    status: Literal["generated", "accepted_for_review", "dismissed"] = "generated"
