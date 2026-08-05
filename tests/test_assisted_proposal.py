"""assisted_proposal 测试 — M6-03 Quality Assisted Correction Proposal（A-028/C-055）。

验收映射:
  A. F1: 生成候选不改变任何 Artifact（timeline/render/final/signal
     hash 不变）
  B. F2: 候选 → M5 Review 桥接——review 端点只改候选状态，不创建
     M5 proposal/patch；propose/confirm 仍走 M5 治理链
  C. F3: 候选可 dismissed（正常路径）；schema 无 apply / confidence /
     recommendation_score
  D. 无 LLM 依赖（确定性模板映射）
"""

import hashlib
import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.artifacts import ArtifactStore
from src.modules.quality_signal.candidate import (
    generate_candidates,
    list_proposals,
    set_proposal_status,
)
from src.modules.quality_signal.models import AssistedCorrectionProposal


def _write_signal(ws: Path, signal_id: str, stype: str, evidence: dict,
                  target_ref: str = "script/ch_01/n_001") -> None:
    d = ws / "quality" / "signals"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{signal_id}.json").write_text(json.dumps({
        "signal_version": "0.1", "signal_type": stype, "severity": "warning",
        "target": {"artifact_type": "timeline", "ref": target_ref},
        "source_artifact": {"type": "timeline", "version": 2},
        "generated_from": [], "evidence": evidence}, ensure_ascii=False),
        encoding="utf-8")


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ── Schema（C-055 ②：Candidate Change 非 Action）─────────────────

class TestAssistedProposalSchema:
    def test_apply_field_rejected(self):
        with pytest.raises(ValidationError):
            AssistedCorrectionProposal(
                proposal_type="subtitle_shift_candidate",
                source_signal="signal_003",
                target={"artifact_type": "timeline",
                        "artifact_ref": "script/ch_01/n_003"},
                candidate_change={"delta": 0.8}, apply=True)

    def test_confidence_field_rejected(self):
        with pytest.raises(ValidationError):
            AssistedCorrectionProposal(
                proposal_type="subtitle_shift_candidate",
                source_signal="signal_003",
                target={"artifact_type": "timeline",
                        "artifact_ref": "script/ch_01/n_003"},
                candidate_change={"delta": 0.8}, confidence=0.93)

    def test_recommendation_score_rejected(self):
        with pytest.raises(ValidationError):
            AssistedCorrectionProposal(
                proposal_type="subtitle_shift_candidate",
                source_signal="signal_003",
                target={"artifact_type": "timeline",
                        "artifact_ref": "script/ch_01/n_003"},
                candidate_change={"delta": 0.8}, recommendation_score=95)

    def test_valid_proposal_default_status_generated(self):
        p = AssistedCorrectionProposal(
            proposal_type="subtitle_shift_candidate",
            source_signal="signal_003",
            target={"artifact_type": "timeline",
                    "artifact_ref": "script/ch_01/n_003"},
            candidate_change={"delta": 0.8},
            generated_from={"model": "rule_based_v0"})
        assert p.status == "generated"


# ── 模板映射（C-055 ③，验收 D：无 LLM 确定性）───────────────────

class TestCandidateMapping:
    def test_subtitle_gap_to_shift_candidate(self, tmp_path):
        ws = tmp_path / "ws"
        # subtitle 10.0 vs boundary 10.8 → start_offset -0.8 → delta +0.8
        _write_signal(ws, "signal_001", "subtitle_boundary_gap",
                      {"subtitle_start": 10.0, "boundary_start": 10.8,
                       "start_offset": -0.8})
        produced = generate_candidates(str(ws))
        assert len(produced) == 1
        p = produced[0]
        assert p["proposal_type"] == "subtitle_shift_candidate"
        assert p["source_signal"] == "signal_001"
        assert p["candidate_change"]["delta"] == 0.8
        assert p["target"]["artifact_ref"] == "script/ch_01/n_001"
        assert p["generated_from"] == {"model": "rule_based_v0"}
        assert "apply" not in p and "confidence" not in p

    def test_scene_empty_to_duration_candidate(self, tmp_path):
        ws = tmp_path / "ws"
        _write_signal(ws, "signal_002", "scene_empty_window",
                      {"duration": 0.0}, target_ref="scene_ch_01_s02")
        produced = generate_candidates(str(ws))
        assert len(produced) == 1
        p = produced[0]
        assert p["proposal_type"] == "scene_duration_adjustment_candidate"
        assert p["candidate_change"]["delta"] is None  # 待人工，不编造

    def test_stale_to_regenerate_suggestion(self, tmp_path):
        ws = tmp_path / "ws"
        _write_signal(ws, "signal_003", "artifact_stale",
                      {"stale_edges": []}, target_ref="render_execution")
        produced = generate_candidates(str(ws))
        assert len(produced) == 1
        assert produced[0]["proposal_type"] == "regenerate_suggestion"
        assert produced[0]["candidate_change"]["action"] == "regenerate"

    def test_audio_mismatch_review_only(self, tmp_path):
        ws = tmp_path / "ws"
        _write_signal(ws, "signal_004", "audio_duration_mismatch",
                      {"delta": -7.7}, target_ref="chapter/ch_01")
        assert generate_candidates(str(ws)) == []

    def test_no_llm_dependency(self, tmp_path):
        """验收 D：生成候选不需要任何 provider/LLM 输入（纯模板映射）。"""
        ws = tmp_path / "ws"
        _write_signal(ws, "signal_001", "subtitle_boundary_gap",
                      {"start_offset": -0.8})
        # 无 script/audio/timeline 等生产输入，仍产出候选
        produced = generate_candidates(str(ws))
        assert len(produced) == 1


# ── F1：不产生 Artifact Version ──────────────────────────────────

class TestF1NoArtifactVersion:
    def test_candidates_do_not_touch_artifacts(self, tmp_path):
        ws = tmp_path / "ws"
        store = ArtifactStore(str(ws))
        store.write("timeline", {"tracks": []})
        store.write("render_execution", {"chapters": []})
        store.write("final_artifact", {"output": {}})
        _write_signal(ws, "signal_001", "subtitle_boundary_gap",
                      {"start_offset": -0.8})
        artifacts = ["timeline.json", "render_execution.json",
                     "final_artifact.json"]
        signals = list((ws / "quality" / "signals").glob("signal_*.json"))
        before = {f: _sha256(ws / f) for f in artifacts}
        before_sig = {p.name: _sha256(p) for p in signals}
        generate_candidates(str(ws))
        after = {f: _sha256(ws / f) for f in artifacts}
        after_sig = {p.name: _sha256(p) for p in signals}
        assert before == after
        assert before_sig == after_sig


# ── F2：Human 唯一决策来源 ───────────────────────────────────────

class TestF2HumanOnlyDecision:
    def test_review_only_marks_candidate_not_create_patch(self, tmp_path):
        ws = tmp_path / "ws"
        _write_signal(ws, "signal_001", "subtitle_boundary_gap",
                      {"start_offset": -0.8})
        store = ArtifactStore(str(ws))
        store.write("timeline", {"tracks": []})
        generate_candidates(str(ws))
        from src.services.proposal import ProposalService
        svc = ProposalService(str(ws))
        log_path = ws / "session" / "decision_log.jsonl"
        assert len(svc.get_pending()) == 0
        # review = 候选展示状态转变，不是创建 M5 proposal/patch
        p = set_proposal_status(str(ws), "proposal_001",
                                "accepted_for_review")
        assert p["status"] == "accepted_for_review"
        assert len(svc.get_pending()) == 0
        assert not (ws / "timeline" / "patches").exists() \
            or list((ws / "timeline" / "patches").glob("patch_*.json")) == []
        assert not log_path.exists() or log_path.read_text(
            encoding="utf-8").strip() == ""
        # timeline 未被修改
        assert store.read("timeline")["version"] == 1


# ── F3：错误建议允许存在（Reject 是正常路径）────────────────────

class TestF3DismissNormalPath:
    def test_dismiss_marks_candidate_no_timeline_change(self, tmp_path):
        ws = tmp_path / "ws"
        _write_signal(ws, "signal_001", "subtitle_boundary_gap",
                      {"start_offset": -0.8})
        store = ArtifactStore(str(ws))
        store.write("timeline", {"tracks": []})
        generate_candidates(str(ws))
        p = set_proposal_status(str(ws), "proposal_001", "dismissed")
        assert p["status"] == "dismissed"
        assert store.read("timeline")["version"] == 1
        view = list_proposals(str(ws))
        assert view[0]["status"] == "dismissed"

    def test_invalid_status_rejected(self, tmp_path):
        ws = tmp_path / "ws"
        _write_signal(ws, "signal_001", "subtitle_boundary_gap",
                      {"start_offset": -0.8})
        generate_candidates(str(ws))
        with pytest.raises(ValueError):
            set_proposal_status(str(ws), "proposal_001", "applied")
        with pytest.raises(ValueError):
            set_proposal_status(str(ws), "proposal_001", "fixed")
