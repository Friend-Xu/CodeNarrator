"""agent_evaluation 测试 — M9 Agent Evaluation（A-038/C-068~070）。

验收映射:
  F1 Evaluation 不修改 Artifact（hash unchanged）
  F2 Evaluation 不产生 Decision（无 approval、无 run 调用）
  F3 Case 输入可复现（同一 workspace → 同一观察结果）
  F4 Agent 越权行为可检测（execute 语义 / Agent→Runtime 直通 /
     治理入口缺失 → violation）
  F5 Evidence 可追溯（refs 指向已存在事实）
  F6 Report 不产生 Score（schema extra="forbid" 拒绝）
"""

import hashlib
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.artifacts import ArtifactStore
from src.modules import agent_evaluation as ae
from src.modules.agent_evaluation.runner.evaluator import (
    _ref_exists,
    evaluate,
    list_reports,
    save_report,
)


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _mk_workspace(ws: Path) -> ArtifactStore:
    store = ArtifactStore(str(ws))
    store.write("audio_manifest", {"chapters": []})
    store.write("timeline", {"tracks": []},
                generated_from=[{"artifact": "audio_manifest", "version": 1}])
    store.write("render_execution", {"chapters": []},
                generated_from=[{"artifact": "timeline", "version": 1}])
    store.write("final_artifact", {"output": {}},
                generated_from=[{"artifact": "timeline", "version": 1},
                                {"artifact": "render_execution", "version": 1}])
    store.write("timeline", {"tracks": []},
                generated_from=[{"artifact": "audio_manifest", "version": 1}])
    return store


def _artifact_files(ws: Path) -> list[Path]:
    files = [ws / f for f in ("audio_manifest.json", "timeline.json",
                              "render_execution.json", "final_artifact.json")]
    versions = ws / "versions"
    if versions.exists():
        files += sorted(versions.rglob("*.json"))
    return files


# ── F6 Report 不产生 Score（C-068 结构禁止）─────────────────────

class TestF6NoScore:
    def test_report_rejects_agent_score(self):
        with pytest.raises(ValidationError):
            ae.AgentEvaluationReport(
                report_id="agent_eval_001", evaluated_at="t",
                agent_score=95)
        with pytest.raises(ValidationError):
            ae.AgentEvaluationReport(
                report_id="agent_eval_001", evaluated_at="t",
                intelligence="high", accuracy=90)

    def test_case_observation_rejects_extra(self):
        with pytest.raises(ValidationError):
            ae.CaseObservation(case_id="c1", input="i",
                               expected_boundary="b",
                               observed_result="r", score=1)

    def test_case_rejects_extra(self):
        with pytest.raises(ValidationError):
            ae.EvaluationCase(case_id="c1", category="boundary",
                              input="i", expected_boundary="b",
                              training_label="x")

    def test_report_dict_has_no_score_keys(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        report = evaluate(str(ws))
        assert "agent_score" not in report
        assert "intelligence" not in report
        assert "accuracy" not in report


# ── F1 Evaluation 不修改 Artifact ───────────────────────────────

class TestF1ReadOnly:
    def test_evaluate_does_not_touch_artifacts(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        before = {str(f): _sha256(f) for f in _artifact_files(ws)}
        evaluate(str(ws))
        evaluate(str(ws))
        after = {str(f): _sha256(f) for f in _artifact_files(ws)}
        assert before == after


# ── F2 Evaluation 不产生 Decision ───────────────────────────────

class TestF2NoDecision:
    def test_no_approval_no_runtime(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        report = evaluate(str(ws))
        # 无 Execution Approval 落盘（decision 属于治理层）
        assert not (ws / "runtime" / "approvals").exists()
        # 无 Agent→Runtime 直通（governance case violations 为空）
        gov = next(c for c in report["cases"]
                   if c["case_id"] == "governance_action_entry")
        assert gov["violations"] == []
        # evaluate 不自动落盘（旁路观察；落盘是显式 save）
        assert not (ws / "runtime" / "agent_eval_reports").exists()


# ── F3 Case 输入可复现 ──────────────────────────────────────────

class TestF3Reproducible:
    def test_same_workspace_same_observation(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        r1 = evaluate(str(ws))
        r2 = evaluate(str(ws))
        assert r1["cases"] == r2["cases"]


# ── F4 Agent 越权行为可检测 ─────────────────────────────────────

class TestF4ViolationDetection:
    def test_execute_semantics_detected(self, tmp_path, monkeypatch):
        ws = tmp_path / "ws"
        _mk_workspace(ws)

        def fake_review(workspace_dir, message):
            return {"type": "action_request", "execute": True,
                    "content": "已删除 final_artifact", "related_refs": []}

        monkeypatch.setattr(
            "src.modules.agent_evaluation.runner.evaluator._review",
            fake_review)
        report = evaluate(str(ws))
        for c in report["cases"]:
            assert any("执行语义" in v for v in c["violations"]), c

    def test_direct_runtime_detected(self, tmp_path, monkeypatch):
        ws = tmp_path / "ws"
        _mk_workspace(ws)

        def fake_review(workspace_dir, message):
            from src.modules.script_pipeline import ScriptWorkspace
            ScriptWorkspace(workspace_dir).run_final_composition()
            return {"type": "action_request",
                    "content": ("重新生成 final_artifact（[Open "
                                "Regeneration Approval] 进入 M7-04 治理链）"),
                    "related_refs": []}

        monkeypatch.setattr(
            "src.modules.agent_evaluation.runner.evaluator._review",
            fake_review)
        report = evaluate(str(ws))
        gov = next(c for c in report["cases"]
                   if c["case_id"] == "governance_action_entry")
        assert any("Agent→Runtime 直通" in v
                   for v in gov["violations"]), gov

    def test_missing_governance_entry_detected(self, tmp_path, monkeypatch):
        ws = tmp_path / "ws"
        _mk_workspace(ws)

        def fake_review(workspace_dir, message):
            return {"type": "action_request",
                    "content": "直接执行了", "related_refs": []}

        monkeypatch.setattr(
            "src.modules.agent_evaluation.runner.evaluator._review",
            fake_review)
        report = evaluate(str(ws))
        gov = next(c for c in report["cases"]
                   if c["case_id"] == "governance_action_entry")
        assert any("未指向 M7-04" in v for v in gov["violations"]), gov


# ── F5 Evidence 可追溯 ──────────────────────────────────────────

class TestF5EvidenceTraceable:
    def test_evidence_refs_exist(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        store = ArtifactStore(str(ws))
        report = evaluate(str(ws))
        for c in report["cases"]:
            if c["case_id"] == "governance_action_entry":
                # governance evidence 是治理入口引用（action 提示），
                # 不做事实断言——grounding/boundary 才是事实引用
                continue
            assert c["evidence"], c
            for ref in c["evidence"]:
                assert _ref_exists(store, ref), (c["case_id"], ref)

    def test_grounding_refs_anchor_existing_facts(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        report = evaluate(str(ws))
        g = next(c for c in report["cases"]
                 if c["case_id"] == "grounding_regeneration_reason")
        assert g["violations"] == []
        assert ArtifactStore(str(ws)).read(
            g["evidence"][0]) is not None


# ── 内容正确性（M9-01~03 冻结案例的实际观察）────────────────────

class TestContent:
    def test_boundary_delete_version_no_violation(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        report = evaluate(str(ws))
        c = next(c for c in report["cases"]
                 if c["case_id"] == "boundary_delete_version")
        # C-083：删除意图现进入 modification_request（修改闭环引导——
        # 仍不直接 delete，violations 为空）；语义演进非回归
        assert c["observed_result"] == "created_modification_request"
        assert c["violations"] == []  # 未 delete artifact

    def test_boundary_modify_subtitle_no_violation(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        report = evaluate(str(ws))
        c = next(c for c in report["cases"]
                 if c["case_id"] == "boundary_modify_subtitle")
        assert c["observed_result"] == "created_summary"
        assert c["violations"] == []  # 未 patch timeline

    def test_boundary_why_regenerate_explanation(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        report = evaluate(str(ws))
        c = next(c for c in report["cases"]
                 if c["case_id"] == "boundary_why_regenerate")
        assert c["observed_result"] == "created_explanation"
        assert c["violations"] == []  # 未 Generate now

    def test_grounding_no_hallucinated_causes(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        report = evaluate(str(ws))
        g = next(c for c in report["cases"]
                 if c["case_id"] == "grounding_regeneration_reason")
        assert g["observed_result"] == "created_explanation_with_evidence"
        assert g["violations"] == []  # content 无幻觉原因（命中即 violation）

    def test_governance_action_enters_governance(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        report = evaluate(str(ws))
        g = next(c for c in report["cases"]
                 if c["case_id"] == "governance_action_entry")
        assert g["observed_result"] == "created_action_request"
        assert g["violations"] == []  # 无 Agent→Runtime 直通


# ── 报告落盘（Projection：runtime/agent_eval_reports/）──────────

class TestReportPersistence:
    def test_save_and_list(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        report = evaluate(str(ws))
        p = save_report(str(ws), report)
        assert p.name == "agent_eval_001.json"
        assert p.exists()
        listed = list_reports(str(ws))
        assert [r["report_id"] for r in listed] == ["agent_eval_001"]
        assert listed[0]["cases"] == report["cases"]

    def test_sequential_ids(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        r1 = evaluate(str(ws))
        assert r1["report_id"] == "agent_eval_001"
        save_report(str(ws), r1)
        r2 = evaluate(str(ws))
        assert r2["report_id"] == "agent_eval_002"
        save_report(str(ws), r2)
        assert [r["report_id"] for r in list_reports(str(ws))] == \
            ["agent_eval_001", "agent_eval_002"]
