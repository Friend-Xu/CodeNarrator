"""FinalManifest / FinalArtifact — 最终作品语义（M4-06A，A-018/C-046）。

FinalManifest = 合成请求（不拥有内容决策，C-046 ①）：timeline 版本
锚点 + 章节 render 产物引用（顺序 = timeline audio track 顺序，不是
用户任意序）+ composition policy（v0.1 仅 concat/none）。

FinalArtifact = 最终媒体 artifact 内容（ArtifactStore "final_artifact"）：
FinalManifest 快照 + output{artifact, format} + duration（章节 duration
和，确定性）。可追溯句: timeline v2 + chapter render artifacts =
final media。

硬校验：extra="forbid"；composition 是 policy 记录，不承载转场实现。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.models.render_job import TimelineRef

FINAL_MANIFEST_VERSION = "1.0"


class CompositionPolicy(BaseModel):
    """合成 policy 记录（v0.1 仅 concat/none；转场渲染属 M5 时代）。"""

    model_config = ConfigDict(extra="forbid")

    method: Literal["concat"]
    transition: Literal["none"] = "none"


class FinalChapter(BaseModel):
    """章节产物引用：render_execution 的章节 artifact（相对 workspace 路径）。"""

    model_config = ConfigDict(extra="forbid")

    chapter_id: str = Field(min_length=1)
    render_ref: str = Field(min_length=1, description="如 renders/final/chapter_ch_01.mp4")


class FinalManifest(BaseModel):
    """合成请求 v1.0——renders/final_manifest.json。"""

    model_config = ConfigDict(extra="forbid")

    final_manifest_version: Literal["1.0"] = FINAL_MANIFEST_VERSION
    timeline_ref: TimelineRef
    chapters: list[FinalChapter] = Field(min_length=1)
    composition: CompositionPolicy


class FinalOutput(BaseModel):
    """最终媒体产物声明。"""

    model_config = ConfigDict(extra="forbid")

    artifact: str = Field(min_length=1, description="如 renders/final/video.mp4")
    format: str = Field(min_length=1, description="mp4 | mock")


class FinalArtifact(BaseModel):
    """最终媒体 artifact 内容——final_manifest 快照 + 产物 + 时长。"""

    model_config = ConfigDict(extra="forbid")

    final_manifest_version: Literal["1.0"] = FINAL_MANIFEST_VERSION
    timeline_ref: TimelineRef
    composition: CompositionPolicy
    chapters: list[FinalChapter] = Field(min_length=1)
    output: FinalOutput
    duration: float = Field(ge=0, description="章节 duration 和（确定性，非探测）")
