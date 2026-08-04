"""AudioBoundaryArtifact — primary temporal source（M4-04，A-016/C-044）。

audio boundaries = 时间事实层（TTS 说话边界）；subtitle track 是该
事实的投影（boundaries projection），不绑死 TTS——未来字幕文本修改 /
ASR 校正 / 多语言只换投影源，不改时间事实层。

segmentation.method:
  boundary   — 节点级边界推导（精确时间，节点文本包含匹配）
  text_ratio — 无匹配回退文本比例分配（估算，不伪造精确时间）

segment_id = script 节点 id（稳定映射，不依赖数组 index）。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

BOUNDARY_VERSION = "0.1"


class BoundarySource(BaseModel):
    """生成输入快照（溯源）：产物引用 + voice 身份 + script 版本。"""

    model_config = ConfigDict(extra="forbid")

    audio_artifact: str = Field(min_length=1, description="如 audio/artifacts/chapter_ch_01.mp3")
    voice_identity: dict = Field(description='{"voice_id", "provider"} 生成输入快照')
    script_version: int = Field(ge=0)


class SegmentationMethod(BaseModel):
    """segment 时间来源：boundary（精确）| text_ratio（估算，C-044 ②）。"""

    model_config = ConfigDict(extra="forbid")

    method: Literal["boundary", "text_ratio"]


class BoundarySegment(BaseModel):
    """单节点时间区间：script 节点 id 锚定 + 说话文本 + [start, end)。"""

    model_config = ConfigDict(extra="forbid")

    segment_id: str = Field(min_length=1, description="script 节点 id（稳定映射，非数组 index）")
    text: str = Field(min_length=1)
    start: float = Field(ge=0)
    end: float = Field(ge=0)


class AudioBoundaryArtifact(BaseModel):
    """单章边界快照——audio/boundaries/chapter_<id>.boundaries.json。"""

    model_config = ConfigDict(extra="forbid")

    boundary_version: Literal["0.1"] = BOUNDARY_VERSION
    source: BoundarySource
    segmentation: SegmentationMethod
    segments: list[BoundarySegment] = Field(default_factory=list)
