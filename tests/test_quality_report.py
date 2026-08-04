"""quality_report 测试 — M6-02 Quality Report Projection（A-027/C-054）。

验收映射:
  A. Projection invariant: 生成 Report 前后 signal hash 不变 +
     artifact hash 不变
  B. Snapshot invariant: signal v1 → report v1；signal v2 → report v2；
     旧 Report 不变化
  C. No score invariant: schema 拒绝 quality_score=90
  D. Correction boundary: quality collect 只观察——不创建 patch /
     proposal（修复必须经 M5 Correction Review 人工判断）
"""

import hashlib
import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.artifacts import ArtifactStore
from src.modules.quality_signal.collector import collect_signals
from src.modules.quality_signal.models import QualityReport
from src.modules.quality_signal.report import generate_report, latest_report


def _write_script(ws: Path, sections: list[dict]) -> None:
    (ws / "planning").mkdir(parents=True, exist_ok=True)
    (ws / "planning" / "script.json").write_text(
        json.dumps({"script_id": "t", "sections": sections},
                   ensure_ascii=False), encoding="utf-8")


def _mk_workspace(ws: Path, duration: float = 1.0) -> ArtifactStore:
    """最小工作区：script（expected 5s）+ audio_manifest（actual duration）
    → S-A01 必然触发（无 LLM、无其他 provider 输入）。"""
    _write_script(ws, [{"section_id": "ch_01", "narration": [
        {"id": "n_001", "text": "a", "target_seconds": 5}]}])
    store = ArtifactStore(str(ws))
    store.write("audio_manifest", {"audio_manifest_version": "1.0",
                                   "chapters": [
                                       {"chapter_id": "ch_01",
                                        "audio_artifact": "a.mp3",
                                        "duration": duration}]})
    return store


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ── C. No score invariant ────────────────────────────────────────

class TestReportSchema:
    def test_score_field_rejected(self):
        with pytest.raises(ValidationError):
            QualityReport(
                report_version="0.1",
                source_snapshot={"signals": [{"ref": "signal_001",
                                              "version": 1}]},
                summary={"total": 1, "error": 0, "warning": 1},
                groups=[], quality_score=90)

    def test_health_field_rejected(self):
        with pytest.raises(ValidationError):
            QualityReport(
                report_version="0.1",
                source_snapshot={"signals": [{"ref": "signal_001",
                                              "version": 1}]},
                summary={"total": 1, "error": 0, "warning": 1},
                groups=[], health="good")

    def test_valid_report(self):
        r = QualityReport(
            report_version="0.1",
            source_snapshot={"signals": [{"ref": "signal_001",
                                          "version": 1}]},
            summary={"total": 5, "error": 2, "warning": 3},
            groups=[{"signal_type": "subtitle_boundary_gap",
                     "signals": ["signal_001"]}])
        assert r.summary.total == 5
        assert r.groups[0].signal_type == "subtitle_boundary_gap"


# ── A. Projection invariant ──────────────────────────────────────

class TestProjectionInvariant:
    def test_report_generation_does_not_touch_anything(self, tmp_path):
        ws = tmp_path / "ws"
        store = _mk_workspace(ws)
        store.write("timeline", {"timeline_version": "0.1", "metadata": {},
                                 "tracks": []})
        collect_signals(str(ws))
        artifacts = ["audio_manifest.json", "timeline.json"]
        signals = list((ws / "quality" / "signals").glob("signal_*.json"))
        before = {f: _sha256(ws / f) for f in artifacts}
        before_sig = {p.name: _sha256(p) for p in signals}
        reports_before = sorted((ws / "quality" / "reports").glob("report_*.json")) \
            if (ws / "quality" / "reports").exists() else []
        report = generate_report(str(ws))
        after = {f: _sha256(ws / f) for f in artifacts}
        after_sig = {p.name: _sha256(p) for p in signals}
        reports_after = sorted((ws / "quality" / "reports").glob("report_*.json"))
        assert before == after
        assert before_sig == after_sig
        # 旧 Report 也不动（B 的一部分：追加而非覆盖）
        for p in reports_before:
            assert _sha256(p) == _sha256(ws / "quality" / "reports" / p.name)
        assert report["report_id"] == "report_001"


# ── B. Snapshot invariant ────────────────────────────────────────

class TestSnapshotInvariant:
    def test_old_report_unchanged_after_new_collect(self, tmp_path):
        ws = tmp_path / "ws"
        store = _mk_workspace(ws, duration=1.0)
        collect_signals(str(ws))
        r1 = generate_report(str(ws))
        assert r1["summary"] == {"total": 1, "error": 0, "warning": 1}
        r1_file = ws / "quality" / "reports" / f"{r1['report_id']}.json"
        r1_hash = _sha256(r1_file)
        # 事实变化（audio duration 修复）→ collect 新 signal → report v2
        store.write("audio_manifest", {"audio_manifest_version": "1.0",
                                       "chapters": [
                                           {"chapter_id": "ch_01",
                                            "audio_artifact": "a.mp3",
                                            "duration": 4.9}]})
        collect_signals(str(ws))
        r2 = generate_report(str(ws))
        # 修复后不再有 mismatch → 新增 signal 是 artifact_stale
        # （timeline 缺省时无；此处仅断言 snapshot 结构）
        assert r2["report_id"] != r1["report_id"]
        assert _sha256(r1_file) == r1_hash  # 旧 Report 不变化
        assert latest_report(str(ws))["report_id"] == r2["report_id"]

    def test_summary_groups_statistics(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        collect_signals(str(ws))
        r = generate_report(str(ws))
        # 统计非评分：total/error/warning 计数，无 score/health
        assert r["summary"]["total"] == 1
        assert r["summary"]["error"] == 0
        assert r["summary"]["warning"] == 1
        assert r["groups"] == [{"signal_type": "audio_duration_mismatch",
                                "signals": ["signal_001"]}]
        assert "score" not in r
        assert "health" not in r


# ── D. Correction boundary ───────────────────────────────────────

class TestCorrectionBoundary:
    def test_collect_never_creates_patch_or_proposal(self, tmp_path):
        ws = tmp_path / "ws"
        store = _mk_workspace(ws)
        store.write("timeline", {"timeline_version": "0.1", "metadata": {},
                                 "tracks": []})
        from src.services.proposal import ProposalService
        svc = ProposalService(str(ws))
        log_path = ws / "session" / "decision_log.jsonl"
        assert len(svc.get_pending()) == 0
        collect_signals(str(ws))
        generate_report(str(ws))
        # 无 correction proposal / 无 patch 落盘 / decision_log 无新增
        assert len(svc.get_pending()) == 0
        assert not (ws / "timeline" / "patches").exists() \
            or list((ws / "timeline" / "patches").glob("patch_*.json")) == []
        assert not log_path.exists() or log_path.read_text(
            encoding="utf-8").strip() == ""
        # timeline 未被修改（Report 是视图，不是修改入口）
        assert store.read("timeline")["version"] == 1
