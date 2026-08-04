"""RenderJob/RenderExecution 契约测试 — M4-05（A-017/C-045）。

验收锚点：render_job_version 字面量 / timeline_ref 版本锚点 /
job = 执行请求（无渲染逻辑字段）/ 结果 artifact 快照可追溯 / extra 硬校验。
"""

import pytest
from pydantic import ValidationError

from src.models.render_job import (RenderChapterResult, RenderExecution,
                                   RenderJob, RenderJobOutput, RendererRef,
                                   TimelineRef)


def _job(**kw) -> dict:
    data = {
        "render_job_version": "0.1",
        "timeline_ref": {"artifact": "timeline", "version": 2},
        "output": {"format": "mp4", "resolution": "1920x1080"},
        "renderer": {"provider": "ffmpeg"},
    }
    data.update(kw)
    return data


def _execution(**kw) -> dict:
    data = {
        "render_job_version": "0.1",
        "timeline_ref": {"artifact": "timeline", "version": 2},
        "renderer": {"provider": "ffmpeg"},
        "output": {"format": "mp4", "resolution": "1920x1080"},
        "chapters": [{"chapter_id": "ch_01",
                      "artifact": "renders/final/chapter_ch_01.mp4",
                      "duration": 2.3, "status": "done"}],
    }
    data.update(kw)
    return data


class TestRenderJob:
    def test_valid_minimal(self):
        j = RenderJob.model_validate(_job())
        assert j.render_job_version == "0.1"
        assert j.timeline_ref.artifact == "timeline" and j.timeline_ref.version == 2
        assert j.output.format == "mp4"
        assert j.renderer.provider == "ffmpeg"

    def test_version_literal_enforced(self):
        with pytest.raises(ValidationError):
            RenderJob.model_validate(_job(render_job_version="0.2"))

    def test_timeline_ref_artifact_literal(self):
        with pytest.raises(ValidationError):
            RenderJob.model_validate(_job(
                timeline_ref={"artifact": "render_manifest", "version": 1}))

    def test_timeline_ref_version_required(self):
        with pytest.raises(ValidationError):
            RenderJob.model_validate(_job(
                timeline_ref={"artifact": "timeline"}))

    def test_output_resolution_default(self):
        j = RenderJob.model_validate(_job(
            output={"format": "mock"}))
        assert j.output.resolution == "1920x1080"

    def test_extra_fields_rejected(self):
        with pytest.raises(ValidationError):
            RenderJob.model_validate(_job(timeline_path="x"))
        with pytest.raises(ValidationError):
            RenderJob.model_validate(_job(
                renderer={"provider": "ffmpeg", "threads": 4}))

    def test_job_has_no_render_logic_fields(self):
        """job = 执行请求：禁渲染参数泄漏（video codec/滤镜等属 provider 内部）。"""
        with pytest.raises(ValidationError):
            RenderJob.model_validate(_job(codec="libx264"))
        with pytest.raises(ValidationError):
            RenderJob.model_validate(_job(ffmpeg_args=["-crf", "23"]))


class TestRenderExecution:
    def test_valid(self):
        e = RenderExecution.model_validate(_execution())
        assert e.chapters[0].status == "done"
        assert e.timeline_ref.version == 2

    def test_extra_rejected(self):
        with pytest.raises(ValidationError):
            RenderExecution.model_validate(_execution(duration_total=42.0))

    def test_chapter_status_literal(self):
        with pytest.raises(ValidationError):
            RenderExecution.model_validate(_execution(
                chapters=[{"chapter_id": "ch_01", "artifact": "a",
                           "duration": 1.0, "status": "failed"}]))

    def test_chapters_min_length(self):
        with pytest.raises(ValidationError):
            RenderExecution.model_validate(_execution(chapters=[]))

    def test_artifact_path_required(self):
        with pytest.raises(ValidationError):
            RenderExecution.model_validate(_execution(
                chapters=[{"chapter_id": "ch_01", "duration": 1.0,
                           "status": "done"}]))


class TestSubModels:
    def test_timeline_ref(self):
        r = TimelineRef(artifact="timeline", version=1)
        assert r.version == 1

    def test_renderer_ref(self):
        r = RendererRef(provider="mock")
        assert r.provider == "mock"

    def test_render_chapter_result(self):
        c = RenderChapterResult(chapter_id="ch_01", artifact="renders/final/a.mock",
                                duration=1.5, status="done")
        assert c.duration == 1.5

    def test_output(self):
        o = RenderJobOutput(format="mock")
        assert o.format == "mock" and o.resolution == "1920x1080"
