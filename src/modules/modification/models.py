"""Modification Loop（C-083）— 修改意图 → Change Proposal → Approval → 应用。

ModificationProposal 是独立 proposal artifact（proposal layer，非 script
artifact layer）：AI 只产候选不落盘（A-007 语义），候选落盘仅在 Human
Approval 后（C-036 Rule 4）。生命周期 draft → impacted → approved →
applied → superseded（不复用 Timeline Patch 生命周期名称）。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# C-083 修正 3：Target Scope 限定三层（不支持 Word/Sentence/Timestamp）
TargetLevel = Literal["chapter", "scene", "narrative_unit"]


class ModificationTarget(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: TargetLevel
    ref: str
    label: str


class ExpectedImpact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenes: list[str] = Field(default_factory=list)
    timeline_sec: list[str] = Field(default_factory=list)
    voice_regeneration: bool = True
    artifacts_stale: list[str] = Field(default_factory=list)


class ModificationProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal_id: str
    status: Literal["draft", "impacted", "approved", "applied",
                    "superseded", "rejected"] = "draft"
    target: ModificationTarget
    change_intent: str
    operation: str
    reason: str
    # 候选 = {narration_id: new_text}（LLM 生成，approved 前不落盘）
    candidate: dict[str, str] = Field(default_factory=dict)
    expected_impact: ExpectedImpact
