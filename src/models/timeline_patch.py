"""TimelinePatch v0.1 — 时间事实修正的受控补丁（M5-02 Patch Model，A-021/C-049）。

M5-01（C-048）冻结语义：Correction 只修改 Timeline Artifact；Patch-first
（Timeline v1 + TimelinePatch → v2，禁止直接 mutate）；三类 Correction Type
（R-T01~T03）；scope 冻结 chapter（禁 global——防未来破坏音频锚点）；
provenance（created_from）保证半年后可追溯"为何存在"。

硬校验（extra="forbid"）：结构性保证 patch 不可能携带修改 script/scene/audio
的字段（Audio immutable 由 PatchTarget.track 排除 "audio" 实现）；类型/轨道
匹配；delta 与 after 一致性（可验证，非冗余）；窗口合法（end >= start）。
subtitle_shift 纯平移（长度不变）；scene_duration_adjustment 只改 end
（TimelineItem 无 duration 字段——[start,end) 承载，end = start + duration）；
audio_boundary_alignment = start 对齐（start += delta，end 不动——对齐
boundary 边界；连续时间线内平移类单 item 必然重叠/越界，故对齐只动 start）。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

TIMELINE_PATCH_VERSION = "0.1"

PATCH_TYPES = ("subtitle_shift", "scene_duration_adjustment",
               "audio_boundary_alignment")


class PatchTarget(BaseModel):
    """修正目标：Timeline 轨道 + TimelineItem.ref 原样（不引入新 ID 体系）。

    track 排除 "audio"——Audio Artifact immutable（C-048 ①/R-T03）。
    """

    model_config = ConfigDict(extra="forbid")

    track: Literal["scene", "subtitle"]
    item_ref: str = Field(min_length=1)


class PatchWindow(BaseModel):
    """时间窗口 [start, end)——TimelineItem 的同一表达（无独立 duration 字段）。"""

    model_config = ConfigDict(extra="forbid")

    start: float = Field(ge=0)
    end: float = Field(ge=0)

    @model_validator(mode="after")
    def _window_ordered(self) -> "PatchWindow":
        if self.end < self.start:
            raise ValueError(f"窗口非法: end {self.end} < start {self.start}")
        return self


class PatchProvenance(BaseModel):
    """provenance：为何存在 + 基于哪个 timeline 版本（版本锚点 = 单跳校验基础）。"""

    model_config = ConfigDict(extra="forbid")

    source: Literal["correction_review"]
    timeline_version: int = Field(ge=1)


class TimelinePatch(BaseModel):
    """Timeline Patch v0.1——patch_type 三选一；patch_id 由存储分配（save 时落盘）。"""

    model_config = ConfigDict(extra="forbid")

    patch_version: Literal["0.1"] = TIMELINE_PATCH_VERSION
    patch_type: Literal["subtitle_shift", "scene_duration_adjustment",
                         "audio_boundary_alignment"]
    target: PatchTarget
    delta_sec: float
    before: PatchWindow
    after: PatchWindow
    scope: Literal["chapter"] = "chapter"
    created_from: PatchProvenance
    decision_origin: Literal["human"] = "human"
    patch_id: str = ""  # 存储分配（save_patch 生成 patch_<seq>）

    @model_validator(mode="after")
    def _type_track_consistency(self) -> "TimelinePatch":
        t, tr = self.patch_type, self.target.track
        if t == "subtitle_shift" and tr != "subtitle":
            raise ValueError(f"subtitle_shift 只允许 subtitle 轨道: {tr}")
        if t in ("scene_duration_adjustment", "audio_boundary_alignment") and tr != "scene":
            raise ValueError(f"{t} 只允许 scene 轨道: {tr}")
        return self

    @model_validator(mode="after")
    def _delta_consistency(self) -> "TimelinePatch":
        t = self.patch_type
        if t == "subtitle_shift":
            # 纯平移：start/end 同移 delta，长度不变
            if abs(self.after.start - (self.before.start + self.delta_sec)) > 1e-6:
                raise ValueError("平移类 patch: after.start 必须 = before.start + delta_sec")
            if abs(self.after.end - (self.before.end + self.delta_sec)) > 1e-6:
                raise ValueError("平移类 patch: after.end 必须 = before.end + delta_sec")
        elif t == "audio_boundary_alignment":
            # 边界对齐：start 对齐 boundary（start += delta；end 不动）
            if abs(self.after.start - (self.before.start + self.delta_sec)) > 1e-6:
                raise ValueError("对齐类 patch: after.start 必须 = before.start + delta_sec")
            if abs(self.after.end - self.before.end) > 1e-6:
                raise ValueError("对齐类 patch: end 不动（只对齐 start 边界）")
        else:  # scene_duration_adjustment：start 不变，只改 end（时长变化）
            if self.delta_sec == 0:
                raise ValueError("scene_duration_adjustment: delta_sec 不能为 0（须改变时长）")
            if abs(self.after.start - self.before.start) > 1e-6:
                raise ValueError("scene_duration_adjustment: start 不变，只改 end")
            if abs(self.after.end - (self.before.end + self.delta_sec)) > 1e-6:
                raise ValueError("scene_duration_adjustment: after.end 必须 = before.end + delta_sec")
        return self
