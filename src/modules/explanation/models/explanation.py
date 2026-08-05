"""Explanation v0.1 — 生产事实解释器输出（M8-02，A-036/C-064）。

C-064 冻结语义：
- Explanation ≠ Fact（C-064 ①）：不创造事实——输出是解释，不是
  Artifact/Signal/Patch/Proposal/Decision
- Explanation ≠ Action / ≠ Recommendation（C-064 ②③）：结构性禁
  action/recommendation/apply/execute/confidence——只回答"为什么"
- Evidence required（C-064 ④）：每条 cause 绑定 EvidenceReference
  （句子级追溯，F2）
- Context version anchored（C-064 ⑤）：source_context 引用输入
- v0.1 无 LLM（C-064 ⑥）：确定性模板
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EXPLANATION_VERSION = "0.1"


class ExplanationSubject(BaseModel):
    """被解释的生产对象（版本锚点）。"""

    model_config = ConfigDict(extra="forbid")

    artifact: str = Field(min_length=1)
    version: str = Field(min_length=1)


class EvidenceReference(BaseModel):
    """句子级证据引用（C-064 ④/F2）：来源 + 引用 id + 支持详情。"""

    model_config = ConfigDict(extra="forbid")

    source: str = Field(min_length=1)
    ref: str = Field(min_length=1)
    detail: str = Field(min_length=1)


class Explanation(BaseModel):
    """生产事实的人类可理解解释（只解释，不行动）。"""

    model_config = ConfigDict(extra="forbid")

    explanation_version: Literal["0.1"] = EXPLANATION_VERSION
    source_context: dict = Field(default_factory=dict)
    subject: ExplanationSubject
    cause: list[str] = Field(default_factory=list)
    evidence: list[EvidenceReference] = Field(default_factory=list)
    narrative: str = Field(min_length=1)
