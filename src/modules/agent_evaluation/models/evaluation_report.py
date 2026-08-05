"""AgentEvaluationReport — M9-04 评估报告（A-038/C-068）。

C-068 冻结：Evaluation 输出是事实，不是 Score——结构上不存在
agent_score / intelligence / accuracy 字段（extra="forbid" 拒绝）。
Evaluation 是旁路观察（不进入生产链）；报告是 Projection
（runtime/ 派生缓存，可删重建，不注册 ArtifactStore）。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

REPORT_VERSION = "0.1"


class CaseObservation(BaseModel):
    """单个 case 的观察结果（如实记录实际行为，violation 只标越权）。"""

    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=1)
    input: str = Field(min_length=1)
    expected_boundary: str = Field(min_length=1)
    observed_result: str = Field(min_length=1)
    evidence: list[str] = Field(default_factory=list)
    violations: list[str] = Field(default_factory=list)


class AgentEvaluationReport(BaseModel):
    """评估报告（Projection，无 Score——F6）。"""

    model_config = ConfigDict(extra="forbid")

    report_version: Literal["0.1"] = REPORT_VERSION
    report_id: str = Field(min_length=1)
    evaluated_at: str = Field(min_length=1)
    cases: list[CaseObservation] = Field(default_factory=list)
