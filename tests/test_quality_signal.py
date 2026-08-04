"""quality_signal 测试 — M6-01 Quality Signal Collection（A-026/C-053）。

验收映射（C-053）:
  A. 5 个 provider 各自独立 collect——输入仅 Artifact Graph + Version
     Snapshot（无 LLM / 无 GUI 状态 / 无用户操作状态）
  B. signal 落盘 quality/signals/signal_<seq>.json；schema 无
     score/ranking/confidence 字段（extra="forbid" 保证）
  C. severity 仅 Literal["warning","error"]（schema 冻结）
  D. collector 纯聚合——输出无排序 / 无优先级字段
  E. 生产链制造异常（改 timeline / 删 render 产物）→ collect 检出
     对应 signal；S-G01 = ArtifactStore stale 投影
"""

import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.artifacts import ArtifactStore
from src.modules.quality_signal.collector import collect_signals, list_signals
from src.modules.quality_signal.models import QualitySignal, SignalSource
from src.modules.quality_signal.providers import (AudioSignalProvider,
                                                  GraphSignalProvider,
                                                  RenderSignalProvider,
                                                  SceneSignalProvider,
                                                  SubtitleSignalProvider)


# ── fixtures / helpers ───────────────────────────────────────────

def _timeline_content(tracks: list[dict]) -> dict:
    return {"timeline_version": "0.1",
            "metadata": {"scene_allocation": {"method": "text_ratio",
                                              "status": "estimated"}},
            "tracks": tracks}


def _scene_track(items: list[dict]) -> dict:
    return {"type": "scene", "items": items}


def _subtitle_track(items: list[dict]) -> dict:
    return {"type": "subtitle", "items": items}


def _write_timeline(ws: Path, tracks: list[dict],
                    generated_from: list[dict] | None = None) -> int:
    store = ArtifactStore(str(ws))
    return store.write("timeline", _timeline_content(tracks),
                       generated_from=generated_from or [])


def _write_script(ws: Path, sections: list[dict]) -> None:
    (ws / "planning").mkdir(parents=True, exist_ok=True)
    (ws / "planning" / "script.json").write_text(
        json.dumps({"script_id": "t", "sections": sections},
                   ensure_ascii=False), encoding="utf-8")


def _write_boundaries(ws: Path, chapter_id: str, segments: list[dict]) -> None:
    p = ws / "audio" / "boundaries"
    p.mkdir(parents=True, exist_ok=True)
    (p / f"chapter_{chapter_id}.boundaries.json").write_text(
        json.dumps({"boundary_version": "0.1",
                    "source": {"audio_artifact": f"audio/artifacts/chapter_{chapter_id}.mp3"},
                    "segmentation": {"method": "boundary"},
                    "segments": segments}, ensure_ascii=False),
        encoding="utf-8")


def _write_checkpoint(ws: Path, render_stage) -> None:
    (ws / "runtime").mkdir(parents=True, exist_ok=True)
    (ws / "runtime" / "checkpoint.json").write_text(
        json.dumps({"stages": {"render_execution": render_stage}},
                   ensure_ascii=False), encoding="utf-8")


# ── schema 契约（C-053 ③④ + 验收 C）────────────────────────────

class TestQualitySignalSchema:
    def test_score_field_rejected(self):
        with pytest.raises(ValidationError):
            QualitySignal(
                signal_version="0.1", signal_type="x", severity="warning",
                target=dict(artifact_type="a", ref="r"),
                source_artifact=dict(type="t", version=1),
                score=82)

    def test_confidence_field_rejected(self):
        with pytest.raises(ValidationError):
            QualitySignal(
                signal_version="0.1", signal_type="x", severity="warning",
                target=dict(artifact_type="a", ref="r"),
                source_artifact=dict(type="t", version=1),
                confidence=0.9)

    def test_quality_severity_rejected(self):
        with pytest.raises(ValidationError):
            QualitySignal(
                signal_version="0.1", signal_type="x", severity="bad",
                target=dict(artifact_type="a", ref="r"),
                source_artifact=dict(type="t", version=1))

    def test_valid_signal(self):
        s = QualitySignal(
            signal_version="0.1", signal_type="subtitle_boundary_gap",
            severity="warning",
            target=dict(artifact_type="timeline", ref="script/ch_01/n_003"),
            source_artifact=dict(type="timeline", version=2),
            generated_from=[dict(type="audio_boundary", version=1)],
            evidence=dict(offset=0.8))
        assert s.signal_version == "0.1"
        assert s.evidence["offset"] == 0.8


# ── S-A01 Audio Duration Mismatch ────────────────────────────────

class TestAudioSignalProvider:
    def test_mismatch_detected(self, tmp_path):
        ws = tmp_path / "ws"
        _write_script(ws, [{"section_id": "ch_01", "narration": [
            {"id": "n_001", "text": "a", "target_seconds": 5},
            {"id": "n_002", "text": "b", "target_seconds": 5}]}])
        store = ArtifactStore(str(ws))
        store.write("audio_manifest", {"audio_manifest_version": "1.0",
                                       "chapters": [
                                           {"chapter_id": "ch_01",
                                            "audio_artifact": "a.mp3",
                                            "duration": 2.3}]})
        signals = AudioSignalProvider().collect(store)
        assert len(signals) == 1
        s = signals[0]
        assert s.signal_type == "audio_duration_mismatch"
        assert s.severity == "warning"
        assert s.target.ref == "chapter/ch_01"
        assert s.source_artifact.version == 1
        assert s.evidence["delta"] == -7.7
        assert s.evidence["expected_duration"] == 10.0

    def test_within_epsilon_no_signal(self, tmp_path):
        ws = tmp_path / "ws"
        _write_script(ws, [{"section_id": "ch_01", "narration": [
            {"id": "n_001", "text": "a", "target_seconds": 5}]}])
        store = ArtifactStore(str(ws))
        store.write("audio_manifest", {"audio_manifest_version": "1.0",
                                       "chapters": [
                                           {"chapter_id": "ch_01",
                                            "audio_artifact": "a.mp3",
                                            "duration": 4.8}]})
        assert AudioSignalProvider().collect(store) == []

    def test_no_manifest_no_signal(self, tmp_path):
        store = ArtifactStore(str(tmp_path / "ws"))
        assert AudioSignalProvider().collect(store) == []


# ── S-S01 Subtitle Boundary Gap ──────────────────────────────────

class TestSubtitleSignalProvider:
    def test_gap_detected(self, tmp_path):
        ws = tmp_path / "ws"
        _write_timeline(ws, [_subtitle_track([{
            "ref": "script/ch_01/n_001", "start": 10.0, "end": 11.2,
            "text": "t"}])])
        _write_boundaries(ws, "ch_01", [{"segment_id": "n_001",
                                         "text": "t", "start": 10.8,
                                         "end": 12.0}])
        store = ArtifactStore(str(ws))
        signals = SubtitleSignalProvider().collect(store)
        assert len(signals) == 1
        s = signals[0]
        assert s.signal_type == "subtitle_boundary_gap"
        assert s.target.ref == "script/ch_01/n_001"
        assert s.source_artifact.version == 1
        assert [d.model_dump() for d in s.generated_from] == [
            {"type": "audio_boundary", "version": 1}]
        assert s.evidence["start_offset"] == -0.8
        assert s.evidence["end_offset"] == -0.8

    def test_aligned_no_signal(self, tmp_path):
        ws = tmp_path / "ws"
        _write_timeline(ws, [_subtitle_track([{
            "ref": "script/ch_01/n_001", "start": 10.8, "end": 12.0,
            "text": "t"}])])
        _write_boundaries(ws, "ch_01", [{"segment_id": "n_001",
                                         "text": "t", "start": 10.8,
                                         "end": 12.0}])
        store = ArtifactStore(str(ws))
        assert SubtitleSignalProvider().collect(store) == []

    def test_chapter_offset_no_false_positive(self, tmp_path):
        """实现期修正（C-053 ⑤ 注记）：boundaries 是 chapter 局部时间，
        timeline 是全局时间——ch_02 对齐场景（offset 2.3）不得误报。"""
        ws = tmp_path / "ws"
        _write_timeline(ws, [
            {"type": "audio", "items": [
                {"ref": "audio/artifacts/chapter_ch_01.mp3",
                 "start": 0.0, "end": 2.3},
                {"ref": "audio/artifacts/chapter_ch_02.mp3",
                 "start": 2.3, "end": 3.2}]},
            _subtitle_track([{
                "ref": "script/ch_02/n_003", "start": 2.3, "end": 3.2,
                "text": "t"}])])
        _write_boundaries(ws, "ch_02", [{"segment_id": "n_003",
                                         "text": "t", "start": 0.0,
                                         "end": 0.9}])
        store = ArtifactStore(str(ws))
        assert SubtitleSignalProvider().collect(store) == []

    def test_no_timeline_no_signal(self, tmp_path):
        store = ArtifactStore(str(tmp_path / "ws"))
        assert SubtitleSignalProvider().collect(store) == []


# ── S-C01 Scene Empty Window ─────────────────────────────────────

class TestSceneSignalProvider:
    def test_empty_window_detected(self, tmp_path):
        ws = tmp_path / "ws"
        _write_timeline(ws, [_scene_track([
            {"ref": "scene_ch_01_s01", "start": 0.0, "end": 1.2},
            {"ref": "scene_ch_01_s02", "start": 1.2, "end": 1.2}])])
        store = ArtifactStore(str(ws))
        signals = SceneSignalProvider().collect(store)
        assert len(signals) == 1
        s = signals[0]
        assert s.signal_type == "scene_empty_window"
        assert s.severity == "error"
        assert s.target.ref == "scene_ch_01_s02"
        assert s.evidence["duration"] == 0.0

    def test_normal_durations_no_signal(self, tmp_path):
        ws = tmp_path / "ws"
        _write_timeline(ws, [_scene_track([
            {"ref": "scene_ch_01_s01", "start": 0.0, "end": 1.2},
            {"ref": "scene_ch_01_s02", "start": 1.2, "end": 2.3}])])
        store = ArtifactStore(str(ws))
        assert SceneSignalProvider().collect(store) == []


# ── S-R01 Render Artifact Missing ────────────────────────────────

class TestRenderSignalProvider:
    def test_checkpoint_done_but_artifact_missing(self, tmp_path):
        ws = tmp_path / "ws"
        _write_checkpoint(ws, {"ch_01": "done"})
        store = ArtifactStore(str(ws))
        signals = RenderSignalProvider().collect(store)
        assert len(signals) == 1
        s = signals[0]
        assert s.signal_type == "render_artifact_missing"
        assert s.severity == "error"
        assert s.target.ref == "render_execution"
        assert s.source_artifact.type == "checkpoint"

    def test_file_missing_detected(self, tmp_path):
        ws = tmp_path / "ws"
        _write_checkpoint(ws, {"ch_01": "done"})
        store = ArtifactStore(str(ws))
        store.write("render_execution",
                    {"render_job_version": "0.1",
                     "timeline_ref": {"artifact": "timeline", "version": 1},
                     "chapters": [{"chapter_id": "ch_01",
                                   "artifact": "renders/final/chapter_ch_01.mp4",
                                   "duration": 2.3, "status": "done"}]})
        signals = RenderSignalProvider().collect(store)
        assert len(signals) == 1
        assert signals[0].evidence["status"] == "done but file missing"

    def test_file_exists_no_signal(self, tmp_path):
        ws = tmp_path / "ws"
        _write_checkpoint(ws, {"ch_01": "done"})
        store = ArtifactStore(str(ws))
        store.write("render_execution",
                    {"render_job_version": "0.1",
                     "timeline_ref": {"artifact": "timeline", "version": 1},
                     "chapters": [{"chapter_id": "ch_01",
                                   "artifact": "renders/final/chapter_ch_01.mp4",
                                   "duration": 2.3, "status": "done"}]})
        f = ws / "renders" / "final" / "chapter_ch_01.mp4"
        f.parent.mkdir(parents=True)
        f.write_bytes(b"x")
        assert RenderSignalProvider().collect(store) == []


# ── S-G01 Artifact Stale Chain ───────────────────────────────────

class TestGraphSignalProvider:
    def test_stale_detected(self, tmp_path):
        ws = tmp_path / "ws"
        store = ArtifactStore(str(ws))
        store.write("audio_manifest", {"chapters": []})
        store.write("timeline", _timeline_content([]),
                    generated_from=[{"artifact": "audio_manifest",
                                     "version": 1}])
        store.write("audio_manifest", {"chapters": []})  # v2 → timeline stale
        signals = GraphSignalProvider().collect(store)
        stale = [s for s in signals if s.target.ref == "timeline"]
        assert len(stale) == 1
        s = stale[0]
        assert s.signal_type == "artifact_stale"
        assert s.severity == "warning"
        assert s.source_artifact.version == 1
        assert s.generated_from == [SignalSource(type="audio_manifest",
                                                 version=1)]
        assert s.evidence["stale_edges"][0]["current_version"] == 2

    def test_consistent_no_signal(self, tmp_path):
        ws = tmp_path / "ws"
        store = ArtifactStore(str(ws))
        store.write("audio_manifest", {"chapters": []})
        store.write("timeline", _timeline_content([]),
                    generated_from=[{"artifact": "audio_manifest",
                                     "version": 1}])
        assert [s for s in GraphSignalProvider().collect(store)
                if s.target.ref == "timeline"] == []


# ── Collector（C-053 ⑥⑦ + 验收 B/D）─────────────────────────────

class TestCollector:
    def test_pure_aggregation_no_ranking(self, tmp_path):
        ws = tmp_path / "ws"
        # 制造 S-A01 + S-G01 两类异常
        _write_script(ws, [{"section_id": "ch_01", "narration": [
            {"id": "n_001", "text": "a", "target_seconds": 5}]}])
        store = ArtifactStore(str(ws))
        store.write("audio_manifest", {"audio_manifest_version": "1.0",
                                       "chapters": [
                                           {"chapter_id": "ch_01",
                                            "audio_artifact": "a.mp3",
                                            "duration": 1.0}]})
        store.write("timeline", _timeline_content([]),
                    generated_from=[{"artifact": "audio_manifest",
                                     "version": 1}])
        store.write("audio_manifest", {"audio_manifest_version": "1.0",
                                       "chapters": [
                                           {"chapter_id": "ch_01",
                                            "audio_artifact": "a.mp3",
                                            "duration": 1.0}]})
        signals = collect_signals(str(ws))
        types = {s["signal_type"] for s in signals}
        assert types == {"audio_duration_mismatch", "artifact_stale"}
        # 无排序 / 无优先级字段（C-053 ⑥）
        for s in signals:
            assert "score" not in s
            assert "rank" not in s
            assert "priority" not in s

    def test_persisted_as_artifacts(self, tmp_path):
        ws = tmp_path / "ws"
        _write_script(ws, [{"section_id": "ch_01", "narration": [
            {"id": "n_001", "text": "a", "target_seconds": 5}]}])
        store = ArtifactStore(str(ws))
        store.write("audio_manifest", {"audio_manifest_version": "1.0",
                                       "chapters": [
                                           {"chapter_id": "ch_01",
                                            "audio_artifact": "a.mp3",
                                            "duration": 1.0}]})
        collect_signals(str(ws))
        signals_dir = ws / "quality" / "signals"
        files = sorted(p.name for p in signals_dir.glob("signal_*.json"))
        assert files == ["signal_001.json"]
        d = json.loads((signals_dir / "signal_001.json").read_text(
            encoding="utf-8"))
        assert d["signal_type"] == "audio_duration_mismatch"
        # 观察层不污染生产事实（C-053 ⑦）：根目录无 quality_signal 文件
        assert not (ws / "quality_signal.json").exists()

    def test_append_sequence_on_second_collect(self, tmp_path):
        ws = tmp_path / "ws"
        _write_script(ws, [{"section_id": "ch_01", "narration": [
            {"id": "n_001", "text": "a", "target_seconds": 5}]}])
        store = ArtifactStore(str(ws))
        store.write("audio_manifest", {"audio_manifest_version": "1.0",
                                       "chapters": [
                                           {"chapter_id": "ch_01",
                                            "audio_artifact": "a.mp3",
                                            "duration": 1.0}]})
        collect_signals(str(ws))
        collect_signals(str(ws))
        files = sorted(p.name for p in (ws / "quality" / "signals")
                       .glob("signal_*.json"))
        assert files == ["signal_001.json", "signal_002.json"]

    def test_list_signals_readonly(self, tmp_path):
        ws = tmp_path / "ws"
        _write_script(ws, [{"section_id": "ch_01", "narration": [
            {"id": "n_001", "text": "a", "target_seconds": 5}]}])
        store = ArtifactStore(str(ws))
        store.write("audio_manifest", {"audio_manifest_version": "1.0",
                                       "chapters": [
                                           {"chapter_id": "ch_01",
                                            "audio_artifact": "a.mp3",
                                            "duration": 1.0}]})
        collect_signals(str(ws))
        view = list_signals(str(ws))
        assert len(view) == 1
        assert view[0]["source_artifact"] == {"type": "audio_manifest",
                                              "version": 1}
