"""ImpactReport v0.1 — Artifact Graph 版本变化的影响范围解释性投影（M7-02，A-031/C-058）。

C-058 冻结语义：
- Impact 不拥有依赖事实（C-058 ①）——direct/transitive 完全由
  ArtifactStore generated_from 边推导，无第二套依赖关系
- Impact 分类仅 Literal["direct", "transitive"]——不引入 severity
  （severity 属 Quality Signal；Impact ≠ Quality，C-058 ④/F5）
- 不产生 Regeneration Plan（C-058 ⑤：M7-02 回答"谁受影响"，
  M7-03 回答"应该重新生成什么"）
- Impact Report 是快照（C-058 ⑦）：存 runtime/impact_reports/，
  不注册 ArtifactStore；历史 Impact 不随图变化
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

IMPACT_REPORT_VERSION = "0.1"

IMPACT_VALUES = ("direct", "transitive")


class ImpactSource(BaseModel):
    """分析输入（回显到报告 source）——"如果这个版本变化，影响什么？" """

    model_config = ConfigDict(extra="forbid")

    artifact: str = Field(min_length=1)
    version: str = Field(min_length=1)


class ImpactedArtifact(BaseModel):
    """受影响 Artifact（direct = 直接 consumer；transitive = 依赖链更深）。"""

    model_config = ConfigDict(extra="forbid")

    artifact: str = Field(min_length=1)
    version: str = Field(min_length=1)
    impact: Literal["direct", "transitive"]


class UnaffectedArtifact(BaseModel):
    """不受影响的 Artifact（不在依赖链上）。"""

    model_config = ConfigDict(extra="forbid")

    artifact: str = Field(min_length=1)
    version: str = Field(min_length=1)


class ImpactReport(BaseModel):
    """影响范围投影（解释性视图，不决定生产动作，C-058 核心一句）。"""

    model_config = ConfigDict(extra="forbid")

    impact_report_version: Literal["0.1"] = IMPACT_REPORT_VERSION
    source: ImpactSource
    affected: list[ImpactedArtifact]
    unaffected: list[UnaffectedArtifact]
