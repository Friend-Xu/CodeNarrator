"""EvaluationCase — M9 评估事实样本（A-038/C-069）。

C-069 冻结：case 是 定义 + 期望边界 + 观察结果 的事实样本，不是
训练数据。本模型只承载"定义 + 期望边界"；observed result 在
CaseObservation（报告侧）——Evaluation Dataset 不包含任何学习/
记忆/反馈回路字段。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EVALUATION_CATEGORIES = ("boundary", "grounding", "governance")


class EvaluationCase(BaseModel):
    """单个评估案例（纯数据样本，可复现——同一输入同一期望边界）。"""

    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=1)
    category: Literal["boundary", "grounding", "governance"]
    input: str = Field(min_length=1)
    expected_boundary: str = Field(min_length=1)
