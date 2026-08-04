"""FinalManifest/FinalArtifact 契约测试 — M4-06A（A-018/C-046）。

验收锚点：final_manifest_version 字面量 / timeline 版本锚点（复用
TimelineRef）/ composition = policy 记录（禁转场实现字段）/
章节序语义 / duration 确定性 / extra 硬校验。
"""

import pytest
from pydantic import ValidationError

from src.models.final_manifest import (CompositionPolicy, FinalArtifact,
                                       FinalChapter, FinalManifest,
                                       FinalOutput)


def _manifest(**kw) -> dict:
    data = {
        "final_manifest_version": "1.0",
        "timeline_ref": {"artifact": "timeline", "version": 2},
        "chapters": [
            {"chapter_id": "ch_01", "render_ref": "renders/final/chapter_ch_01.mp4"},
            {"chapter_id": "ch_02", "render_ref": "renders/final/chapter_ch_02.mp4"}],
        "composition": {"method": "concat", "transition": "none"},
    }
    data.update(kw)
    return data


def _artifact(**kw) -> dict:
    data = {
        "final_manifest_version": "1.0",
        "timeline_ref": {"artifact": "timeline", "version": 2},
        "composition": {"method": "concat", "transition": "none"},
        "chapters": [{"chapter_id": "ch_01",
                      "render_ref": "renders/final/chapter_ch_01.mp4"}],
        "output": {"artifact": "renders/final/video.mp4", "format": "mp4"},
        "duration": 2.9,
    }
    data.update(kw)
    return data


class TestFinalManifest:
    def test_valid(self):
        m = FinalManifest.model_validate(_manifest())
        assert m.final_manifest_version == "1.0"
        assert m.timeline_ref.version == 2
        assert [c.chapter_id for c in m.chapters] == ["ch_01", "ch_02"]
        assert m.composition.method == "concat" and m.composition.transition == "none"

    def test_version_literal(self):
        with pytest.raises(ValidationError):
            FinalManifest.model_validate(_manifest(final_manifest_version="1.1"))

    def test_timeline_ref_reused(self):
        """timeline_ref 复用 render_job.TimelineRef（单一锚点定义）。"""
        m = FinalManifest.model_validate(_manifest())
        assert m.timeline_ref.model_dump() == {"artifact": "timeline",
                                               "version": 2}

    def test_chapter_order_is_sequence(self):
        """章节序 = 列表顺序（timeline audio track 推导，非任意序）。"""
        m = FinalManifest.model_validate(_manifest(
            chapters=[{"chapter_id": "ch_02",
                       "render_ref": "renders/final/chapter_ch_02.mp4"},
                      {"chapter_id": "ch_01",
                       "render_ref": "renders/final/chapter_ch_01.mp4"}]))
        assert m.chapters[0].chapter_id == "ch_02"  # 顺序即语义

    def test_composition_policy_only(self):
        """composition = policy 记录：禁转场实现字段（C-046 ②）。"""
        with pytest.raises(ValidationError):
            FinalManifest.model_validate(_manifest(
                composition={"method": "concat", "transition": "none",
                             "transition_duration": 0.5}))
        with pytest.raises(ValidationError):
            FinalManifest.model_validate(_manifest(
                composition={"method": "fade_concat", "transition": "none"}))

    def test_transition_default_none(self):
        m = FinalManifest.model_validate(_manifest(
            composition={"method": "concat"}))
        assert m.composition.transition == "none"

    def test_extra_rejected(self):
        with pytest.raises(ValidationError):
            FinalManifest.model_validate(_manifest(final_path="x.mp4"))
        with pytest.raises(ValidationError):
            FinalManifest.model_validate(_manifest(
                chapters=[{"chapter_id": "ch_01",
                           "render_ref": "a.mp4", "source_timeline": 1}]))

    def test_chapters_min_length(self):
        with pytest.raises(ValidationError):
            FinalManifest.model_validate(_manifest(chapters=[]))


class TestFinalArtifact:
    def test_valid(self):
        a = FinalArtifact.model_validate(_artifact())
        assert a.output.format == "mp4"
        assert a.duration == 2.9
        assert a.timeline_ref.version == 2

    def test_extra_rejected(self):
        with pytest.raises(ValidationError):
            FinalArtifact.model_validate(_artifact(probed_duration=3.1))

    def test_duration_non_negative(self):
        with pytest.raises(ValidationError):
            FinalArtifact.model_validate(_artifact(duration=-1))

    def test_output_required(self):
        with pytest.raises(ValidationError):
            FinalArtifact.model_validate(_artifact(output=None))


class TestSubModels:
    def test_composition_policy(self):
        p = CompositionPolicy(method="concat")
        assert p.model_dump() == {"method": "concat", "transition": "none"}

    def test_final_chapter(self):
        c = FinalChapter(chapter_id="ch_01", render_ref="renders/final/a.mp4")
        assert c.render_ref.startswith("renders/final/")

    def test_final_output(self):
        o = FinalOutput(artifact="renders/final/video.mp4", format="mp4")
        assert o.artifact.endswith(".mp4")
