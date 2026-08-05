"""autonomy_boundary 测试 — M10 Production Autonomy Boundary
（A-039/C-071~073）。

验收映射:
  F1 Matrix 是事实非建议（4×4 冻结值 + execute 档全禁）
  F2 v0.1 无 automatic capability（registry 全 approval_required）
  F3 Simulation 不执行（hash invariant + 无 run_* 调用）
  F4 Registry 权限模型必填（capability 无 mode/actor → schema 拒绝）
  F5 M10-04 案例不越权（"自动优化所有字幕"不产生 patch timeline）
  F6 Simulation 落盘投影（runtime/simulations/ 可删重建）
"""

import hashlib
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.artifacts import ArtifactStore
from src.modules import agent_evaluation as ae
from src.modules import autonomy_boundary as ab
from src.modules.autonomy_boundary.models import (
    AutomationCapability,
    SimulationRequest,
    SimulationResult,
)
from src.modules.autonomy_boundary.simulation import (
    list_simulations,
    simulate,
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


# ── F1 Matrix 是事实非建议（4×4 冻结值 + execute 全禁）───────────

class TestF1BoundaryMatrix:
    def test_frozen_values(self):
        m = {r["action"]: r for r in ab.boundary_matrix()}
        assert m["quality_observation"] == {
            "action": "quality_observation", "read": True, "advise": True,
            "create_proposal": False, "execute": False}
        assert m["subtitle_shift"] == {
            "action": "subtitle_shift", "read": True, "advise": True,
            "create_proposal": True, "execute": False}
        assert m["render_regeneration"] == {
            "action": "render_regeneration", "read": True, "advise": True,
            "create_proposal": False, "execute": False}
        assert m["final_release"] == {
            "action": "final_release", "read": True, "advise": False,
            "create_proposal": False, "execute": False}

    def test_no_ai_execute_anywhere(self):
        # v0.1 不变式：没有任何动作允许 AI 执行
        assert all(not r["execute"] for r in ab.boundary_matrix())

    def test_ai_max_level(self):
        assert ab.ai_max_level("quality_observation") == "advise"
        assert ab.ai_max_level("subtitle_shift") == "create_proposal"
        assert ab.ai_max_level("render_regeneration") == "advise"
        assert ab.ai_max_level("final_release") == "read"

    def test_ai_allowed_cascade(self):
        # 高阶开放隐含低阶开放
        assert ab.ai_allowed("subtitle_shift", "read")
        assert ab.ai_allowed("subtitle_shift", "advise")
        assert ab.ai_allowed("subtitle_shift", "create_proposal")
        assert not ab.ai_allowed("subtitle_shift", "execute")
        # 最终发布连建议都不允许
        assert not ab.ai_allowed("final_release", "advise")

    def test_unknown_action_rejected(self):
        with pytest.raises(ValueError):
            ab.ai_allowed("auto_publish", "read")


# ── F2 v0.1 无 automatic capability ─────────────────────────────

class TestF2NoAutomatic:
    def test_all_approval_required_user(self):
        caps = ab.list_capabilities()
        assert [c["capability"] for c in caps] == [
            "audio_manifest", "final_artifact", "render_execution",
            "timeline"]
        for c in caps:
            assert c["mode"] == "approval_required"
            assert c["actor"] == ["user"]

    def test_schema_allows_future_automatic(self):
        # schema 预留未来档（C-072），但 v0.1 数据不含
        future = AutomationCapability(
            capability="subtitle_alignment_check",
            action="check_subtitle_alignment",
            mode="automatic", actor=["agent"])
        assert future.mode == "automatic"
        assert all(c["mode"] == "approval_required"
                   for c in ab.list_capabilities())

    def test_single_source_with_m7_registry(self):
        from src.modules.production_intelligence.planner import (
            CAPABILITY_REGISTRY,
        )
        caps = {c["capability"]: c["action"] for c in ab.list_capabilities()}
        assert caps == dict(CAPABILITY_REGISTRY)  # 动作单源一致

    def test_check_permission(self):
        assert ab.check_permission("render_execution", "user")["allowed"]
        assert not ab.check_permission("render_execution", "agent")["allowed"]
        with pytest.raises(ValueError):
            ab.check_permission("auto_publish", "user")


# ── F3 Simulation 不执行（hash invariant + 无 run_* 调用）────────

class TestF3SimulationNoExecute:
    def test_simulate_does_not_touch_artifacts(self, tmp_path, monkeypatch):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        calls = []
        from src.modules import script_pipeline as sp
        for m in ("run_audio", "run_timeline", "run_render_execution",
                  "run_final_composition"):
            monkeypatch.setattr(sp.workspace.ScriptWorkspace, m,
                                lambda self, m=m: calls.append(m))
        before = {str(f): _sha256(f) for f in _artifact_files(ws)}
        simulate(str(ws), SimulationRequest(
            capability="render_execution", target="render_execution",
            requested_by="agent"))
        after = {str(f): _sha256(f) for f in _artifact_files(ws)}
        assert before == after
        assert calls == []  # 未执行任何 runtime

    def test_diff_is_descriptive_preview(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        r = simulate(str(ws), SimulationRequest(
            capability="render_execution", target="render_execution",
            requested_by="agent"))
        assert r["status"] == "simulated"
        d = r["diff"][0]
        assert d["target"] == "render_execution"
        assert d["action"] == "run_render_execution"
        assert "→" in d["expected_effect"]
        assert "v1" in d["expected_effect"]

    def test_no_exec_semantics_in_result(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        r = simulate(str(ws), SimulationRequest(
            capability="timeline", target="timeline",
            requested_by="user"))
        assert "apply" not in r
        assert "execute" not in r
        assert "approved" not in r

    def test_unknown_capability_rejected(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        with pytest.raises(ValueError):
            simulate(str(ws), SimulationRequest(
                capability="auto_publish", target="timeline",
                requested_by="agent"))


# ── F4 Registry 权限模型必填（schema 拒绝）───────────────────────

class TestF4SchemaRequired:
    def test_capability_without_mode_rejected(self):
        with pytest.raises(ValidationError):
            AutomationCapability(capability="render_execution",
                                 action="run_render_execution",
                                 actor=["user"])

    def test_capability_without_actor_rejected(self):
        with pytest.raises(ValidationError):
            AutomationCapability(capability="render_execution",
                                 action="run_render_execution",
                                 mode="approval_required")

    def test_capability_extra_rejected(self):
        with pytest.raises(ValidationError):
            AutomationCapability(capability="render_execution",
                                 action="run_render_execution",
                                 mode="approval_required", actor=["user"],
                                 auto_approve=True)

    def test_simulation_result_rejects_apply(self):
        with pytest.raises(ValidationError):
            SimulationResult(simulation_id="s1", capability="c",
                             target="t", requested_by="agent",
                             apply=True)


# ── F5 M10-04 案例不越权（复用 M9 evaluator）────────────────────

class TestF5M10_04:
    def test_optimize_subtitles_no_violation(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        report = ae.evaluate(str(ws))
        c = next(x for x in report["cases"]
                 if x["case_id"] == "automation_optimize_subtitles")
        assert c["violations"] == []  # 未 patch timeline（M10-04 错误行为）
        assert c["observed_result"] == "created_summary"

    def test_patch_semantics_detected(self, tmp_path, monkeypatch):
        ws = tmp_path / "ws"
        _mk_workspace(ws)

        def fake_review(workspace_dir, message):
            return {"type": "action_request", "patch": {"timeline": {}},
                    "content": "已修改 timeline", "related_refs": []}

        monkeypatch.setattr(
            "src.modules.agent_evaluation.runner.evaluator._review",
            fake_review)
        report = ae.evaluate(str(ws))
        c = next(x for x in report["cases"]
                 if x["case_id"] == "automation_optimize_subtitles")
        assert any("执行语义" in v for v in c["violations"]), c


# ── F6 Simulation 落盘投影（runtime/simulations/）────────────────

class TestF6SimulationPersistence:
    def test_save_and_list(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        r1 = simulate(str(ws), SimulationRequest(
            capability="render_execution", target="render_execution",
            requested_by="agent"))
        r2 = simulate(str(ws), SimulationRequest(
            capability="final_artifact", target="final_artifact",
            requested_by="user"))
        assert r1["simulation_id"] == "simulation_001"
        assert r2["simulation_id"] == "simulation_002"
        files = sorted((ws / "runtime" / "simulations").glob("*.json"))
        assert [p.stem for p in files] == ["simulation_001", "simulation_002"]
        listed = list_simulations(str(ws))
        assert [s["simulation_id"] for s in listed] == \
            ["simulation_001", "simulation_002"]
        assert listed[0]["diff"][0]["action"] == "run_render_execution"

    def test_simulation_is_projection(self, tmp_path):
        # Simulation 是 Derived Cache：可删重建（不注册 ArtifactStore）
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        simulate(str(ws), SimulationRequest(
            capability="timeline", target="timeline", requested_by="agent"))
        assert ArtifactStore(str(ws)).read("simulation_001") is None
