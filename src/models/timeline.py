"""TimelineIR — 时间事实层（M4-04 Temporal Composition Contract，A-016/C-044）。

编排型 Timeline（不是编辑器产物）：三个时间事实（scene allocation /
audio / subtitle timing）统一为全局连续时间线——chapter N 起始 =
前章时长累积（final render 的单一时间事实）。

硬校验：extra="forbid"；metadata.scene_allocation{method, status}——
text_ratio 分配是 composition decision（status:"estimated"），不是
真实时间（C-033 教训：禁止 confidence/score；C-044 冻结条款：未来
Timeline UI 不得把 estimated 时间当作人工确认过的事实时间）。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TIMELINE_VERSION = "0.1"


class TimelineItem(BaseModel):
    """单条时间项：ref（资产/来源锚点）+ [start, end)；subtitle 带 text。"""

    model_config = ConfigDict(extra="forbid")

    ref: str = Field(min_length=1, description="scene_<step_id> / audio artifact / script/<ch>/<node>")
    start: float = Field(ge=0)
    end: float = Field(ge=0)
    text: str | None = Field(default=None, description="仅 subtitle track（boundaries projection 内容）")


class TimelineTrack(BaseModel):
    """轨道：scene（分配）/ audio（章节音频）/ subtitle（boundaries 投影）。"""

    model_config = ConfigDict(extra="forbid")

    type: Literal["scene", "audio", "subtitle"]
    items: list[TimelineItem] = Field(default_factory=list)


class SceneAllocationMeta(BaseModel):
    """scene 时间分配元数据——composition decision，非真实时间。"""

    model_config = ConfigDict(extra="forbid")

    method: Literal["text_ratio"]
    status: Literal["estimated"]


class TimelineMetadata(BaseModel):
    """时间线元数据：分配方法（估算标注，防未来 Timeline UI 误读为人工确认）。"""

    model_config = ConfigDict(extra="forbid")

    scene_allocation: SceneAllocationMeta


class TimelineIR(BaseModel):
    """Timeline IR v0.1——timeline.json（ArtifactStore artifact "timeline"）。"""

    model_config = ConfigDict(extra="forbid")

    timeline_version: Literal["0.1"] = TIMELINE_VERSION
    metadata: TimelineMetadata
    tracks: list[TimelineTrack] = Field(min_length=1)
