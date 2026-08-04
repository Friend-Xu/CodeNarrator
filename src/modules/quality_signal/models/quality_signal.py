"""QualitySignal v0.1 — 生产链质量事实异常（M6-01 Collection，A-026/C-053）。

C-052/C-053 冻结语义：
- Signal 是事实异常描述，不是质量评价——schema 结构性禁止
  score / ranking / confidence / grade / recommendation_score
  （extra="forbid" + 无此类字段；C-033 非质量评分原则延续）
- severity 描述"处理优先级"（warning/error），不是"内容好坏"
- 每个 Signal 绑定事实来源（source_artifact 版本锚点 + generated_from
  输入事实）——可追溯（C-053 ③）
- Signal 不携带修复意图（无 patch / 无建议——修复归 M5 Correction
  Governance）；生命周期 reviewed/dismissed 属 M6-02 Report 层，
  v0.1 只生成（Signal 不是任务）
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SIGNAL_VERSION = "0.1"

SIGNAL_TYPES = ("audio_duration_mismatch", "subtitle_boundary_gap",
                "scene_empty_window", "render_artifact_missing",
                "artifact_stale")


class SignalTarget(BaseModel):
    """哪里异常：事实域 + 引用（ref 用生产链既有 id 体系，不引入新 ID）。"""

    model_config = ConfigDict(extra="forbid")

    artifact_type: str = Field(min_length=1)
    ref: str = Field(min_length=1)


class SignalSource(BaseModel):
    """事实来源：基于哪个事实（版本锚点，C-036 延续）。"""

    model_config = ConfigDict(extra="forbid")

    type: str = Field(min_length=1)
    version: int = Field(ge=0)


class QualitySignal(BaseModel):
    """确定性规则 → 异常 Signal（观察层产物，非决策）。"""

    model_config = ConfigDict(extra="forbid")

    signal_version: Literal["0.1"] = SIGNAL_VERSION
    signal_type: str = Field(min_length=1)
    severity: Literal["warning", "error"]
    target: SignalTarget
    source_artifact: SignalSource
    generated_from: list[SignalSource] = Field(default_factory=list)
    evidence: dict = Field(default_factory=dict)
