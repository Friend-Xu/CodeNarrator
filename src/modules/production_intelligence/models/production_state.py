"""ProductionStateReport v0.1 — Artifact Graph 状态的人类可读投影（M7-01，A-030/C-057）。

C-057 冻结语义：
- State Projection 不产生状态——state 是 projection 字段，不是
  Artifact 本身的新状态（C-057 ①②）
- 状态枚举仅 Literal["current","stale","missing","unknown"]——
  禁止 healthy/warning/bad/failed_quality（State ≠ Quality，
  C-052 Signal ≠ Score 同理）
- stale 只消费 ArtifactStore 事实（generated_from / stale_edges）——
  不重新计算（C-057 ④）
- 投影不注册 ArtifactStore（运行时视图，git status 类比，C-057 ⑤）
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PROJECTION_VERSION = "0.1"

STATE_VALUES = ("current", "stale", "missing", "unknown")


class StaleReason(BaseModel):
    """stale 的来源事实（直接映射 stale_edges，不重新计算，C-057 ④）。"""

    model_config = ConfigDict(extra="forbid")

    source: str = Field(min_length=1)
    source_version: str = Field(min_length=1)


class ArtifactState(BaseModel):
    """单个 Artifact 的投影状态（version 人类可读 "vN" 格式）。"""

    model_config = ConfigDict(extra="forbid")

    type: str = Field(min_length=1)
    ref: str = Field(min_length=1)
    version: str = ""
    state: Literal["current", "stale", "missing", "unknown"]
    stale_reason: StaleReason | None = None


class ProductionStateReport(BaseModel):
    """生产状态投影（只读视图；生成/删除均不影响 Artifact Graph）。"""

    model_config = ConfigDict(extra="forbid")

    projection_version: Literal["0.1"] = PROJECTION_VERSION
    workspace: str = Field(min_length=1)
    generated_at: str = Field(min_length=1)
    artifacts: list[ArtifactState]
