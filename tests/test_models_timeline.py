"""TimelineIR 契约测试 — M4-04（A-016/C-044）。

验收锚点：timeline_version 字面量 / 全局连续时间线语义 /
text_ratio = estimated composition decision（禁 confidence）/ extra 硬校验。
"""

import pytest
from pydantic import ValidationError

from src.models.timeline import (SceneAllocationMeta, TimelineIR, TimelineItem,
                                 TimelineMetadata, TimelineTrack)


def _timeline(**kw) -> dict:
    data = {
        "timeline_version": "0.1",
        "metadata": {"scene_allocation": {"method": "text_ratio",
                                          "status": "estimated"}},
        "tracks": [
            {"type": "scene", "items": [
                {"ref": "scene_ch_01_s01", "start": 0.0, "end": 8.5}]},
            {"type": "audio", "items": [
                {"ref": "audio/artifacts/chapter_ch_01.mp3", "start": 0.0,
                 "end": 42.0}]},
            {"type": "subtitle", "items": [
                {"ref": "script/ch_01/n_001", "text": "数据库索引提高查询速度",
                 "start": 12.3, "end": 15.8}]},
        ],
    }
    data.update(kw)
    return data


class TestTimelineIR:
    def test_valid_minimal(self):
        t = TimelineIR.model_validate(_timeline())
        assert t.timeline_version == "0.1"
        assert [tr.type for tr in t.tracks] == ["scene", "audio", "subtitle"]

    def test_version_literal_enforced(self):
        with pytest.raises(ValidationError):
            TimelineIR.model_validate(_timeline(timeline_version="0.2"))

    def test_extra_fields_rejected(self):
        with pytest.raises(ValidationError):
            TimelineIR.model_validate(_timeline(extra_field="x"))
        with pytest.raises(ValidationError):
            TimelineIR.model_validate(_timeline(
                tracks=[{"type": "scene", "items": [
                    {"ref": "r", "start": 0, "end": 1, "motion": "pan"}]}]))

    def test_track_type_enum(self):
        with pytest.raises(ValidationError):
            TimelineIR.model_validate(_timeline(
                tracks=[{"type": "video", "items": []}]))

    def test_empty_tracks_rejected(self):
        with pytest.raises(ValidationError):
            TimelineIR.model_validate(_timeline(tracks=[]))

    def test_scene_allocation_estimated(self):
        """冻结条款：分配是 composition decision（estimated），非真实时间。"""
        t = TimelineIR.model_validate(_timeline())
        assert t.metadata.scene_allocation.model_dump() == {
            "method": "text_ratio", "status": "estimated"}

    def test_confidence_forbidden(self):
        """C-033 教训：metadata 禁 confidence/score 字段（extra 硬校验）。"""
        with pytest.raises(ValidationError):
            TimelineIR.model_validate(_timeline(
                metadata={"scene_allocation": {
                    "method": "text_ratio", "status": "estimated",
                    "confidence": 0.82}}))

    def test_allocation_method_enum(self):
        with pytest.raises(ValidationError):
            TimelineIR.model_validate(_timeline(
                metadata={"scene_allocation": {"method": "equal",
                                               "status": "estimated"}}))

    def test_subtitle_item_carries_text(self):
        t = TimelineIR.model_validate(_timeline())
        sub = next(tr for tr in t.tracks if tr.type == "subtitle")
        assert sub.items[0].text == "数据库索引提高查询速度"
        assert sub.items[0].ref == "script/ch_01/n_001"

    def test_scene_item_no_text(self):
        t = TimelineIR.model_validate(_timeline())
        scene = next(tr for tr in t.tracks if tr.type == "scene")
        assert scene.items[0].text is None

    def test_time_range_validation(self):
        with pytest.raises(ValidationError):
            TimelineIR.model_validate(_timeline(
                tracks=[{"type": "scene", "items": [
                    {"ref": "r", "start": -1, "end": 1}]}]))

    def test_ref_required(self):
        with pytest.raises(ValidationError):
            TimelineIR.model_validate(_timeline(
                tracks=[{"type": "scene", "items": [
                    {"start": 0, "end": 1}]}]))


class TestSubModels:
    def test_scene_allocation_meta(self):
        m = SceneAllocationMeta(method="text_ratio", status="estimated")
        assert m.status == "estimated"

    def test_timeline_item_optional_text(self):
        i = TimelineItem(ref="audio/x.mp3", start=0.0, end=1.0)
        assert i.text is None
        i2 = TimelineItem(ref="script/a/b", start=0.0, end=1.0, text="t")
        assert i2.text == "t"

    def test_timeline_metadata_wraps_allocation(self):
        t = TimelineMetadata(scene_allocation=SceneAllocationMeta(
            method="text_ratio", status="estimated"))
        assert t.scene_allocation.method == "text_ratio"
