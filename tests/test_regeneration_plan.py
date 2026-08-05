"""regeneration_plan 测试 — M7-03 Regeneration Planning（A-032/C-059）。

验收映射:
  F1 No Artifact Mutation: 生成 Plan 前后 artifact hash unchanged
  F2 Impact Source Only: 输入 timeline v2，改变 graph → 输出自动变化
  F3 Runtime Validity: step 必须对应 existing runtime；无 runtime →
     "unknown_capability"（不能伪造）
  F4 No Execution: API 允许 POST /production/plan + GET
     /production/plans；禁止 POST /production/plan/apply、/run
  F5 Approval Boundary: Plan 无 approvedBy / approvedAt
"""

import hashlib
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.artifacts import ArtifactStore
from src.modules.production_intelligence.impact import analyze_impact
from src.modules.production_intelligence.models import RegenerationPlan
from src.modules.production_intelligence.planner import (
    CAPABILITY_REGISTRY,
    UNKNOWN_CAPABILITY,
    generate_plan,
    list_plans,
)


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _mk_chain(ws: Path) -> ArtifactStore:
    """链式图（final 只连 render——纯链，C-046 双版本边在 F2 加）。"""
    store = ArtifactStore(str(ws))
    store.write("audio_manifest", {"chapters": []})
    store.write("timeline", {"tracks": []},
                generated_from=[{"artifact": "audio_manifest", "version": 1}])
    store.write("render_execution", {"chapters": []},
                generated_from=[{"artifact": "timeline", "version": 1}])
    store.write("final_artifact", {"output": {}},
                generated_from=[{"artifact": "render_execution", "version": 1}])
    return store


def _make_impact(ws: Path, source: str = "timeline") -> str:
    report = analyze_impact(str(ws), source)
    return report["report_id"]


# ── F5 Approval Boundary ─────────────────────────────────────────

class TestSchema:
    def test_approved_by_rejected(self):
        with pytest.raises(ValidationError):
            RegenerationPlan(
                plan_version="0.1",
                source={"artifact": "timeline", "version": "v2"},
                impact_report_ref="impact_001",
                steps=[], approvedBy="user")

    def test_approved_at_rejected(self):
        with pytest.raises(ValidationError):
            RegenerationPlan(
                plan_version="0.1",
                source={"artifact": "timeline", "version": "v2"},
                impact_report_ref="impact_001",
                steps=[], approvedAt="2026-08-05")

    def test_status_enum_frozen(self):
        with pytest.raises(ValidationError):
            RegenerationPlan(
                plan_version="0.1",
                source={"artifact": "timeline", "version": "v2"},
                impact_report_ref="impact_001",
                steps=[], status="approved")


# ── 拓扑序固定验收（M7-03 最容易出现的真实 bug）──────────────────

class TestTopologicalOrder:
    """Regeneration Plan 表达可恢复路径——步骤必须遵循依赖序。

    timeline v2 → render_execution → final_artifact：
    Plan 必须 1. render_execution 2. final_composition（final 依赖
    render 产物）；顺序错误会影响 M7-04 Approval 可信度。
    """

    def test_chain_render_before_final(self, tmp_path):
        """链式图（final 只连 render）：render direct / final transitive。"""
        ws = tmp_path / "ws"
        _mk_chain(ws)
        rid = _make_impact(ws)
        plan = generate_plan(str(ws), rid, "timeline")
        assert [s["target"] for s in plan["steps"]] == [
            "render_execution", "final_artifact"]
        assert [s["action"] for s in plan["steps"]] == [
            "run_render_execution", "run_final_composition"]

    def test_dual_edge_same_layer_render_before_final(self, tmp_path):
        """双版本边（final 直连 timeline + render）：同层也须 render 先
        （按被依赖数升序，非 alphabet 序——实现期修正场景）。"""
        ws = tmp_path / "ws"
        store = _mk_chain(ws)
        store.write("final_artifact", {"output": {}},
                    generated_from=[{"artifact": "timeline", "version": 1},
                                    {"artifact": "render_execution",
                                     "version": 1}])
        rid = _make_impact(ws)
        plan = generate_plan(str(ws), rid, "timeline")
        assert [s["target"] for s in plan["steps"]] == [
            "render_execution", "final_artifact"]


# ── F1 No Artifact Mutation ──────────────────────────────────────

class TestF1NoArtifactMutation:
    def test_generate_plan_does_not_touch_artifacts(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        rid = _make_impact(ws)
        artifacts = ["audio_manifest.json", "timeline.json",
                     "render_execution.json", "final_artifact.json"]
        before = {f: _sha256(ws / f) for f in artifacts}
        plan = generate_plan(str(ws), rid, "timeline")
        after = {f: _sha256(ws / f) for f in artifacts}
        assert before == after
        assert plan["plan_id"] == "plan_001"
        assert plan["status"] == "generated"


# ── F2 Impact Source Only ────────────────────────────────────────

class TestF2ImpactSourceOnly:
    def test_graph_change_alters_plan(self, tmp_path):
        ws = tmp_path / "ws"
        store = _mk_chain(ws)
        # 链式图：timeline → render → final（final 不直连 timeline）
        rid1 = _make_impact(ws)
        p1 = generate_plan(str(ws), rid1, "timeline")
        assert [s["target"] for s in p1["steps"]] == ["render_execution",
                                                      "final_artifact"]
        # 加 C-046 双版本边：final 直连 timeline → impact 变 → plan 变
        store.write("final_artifact", {"output": {}},
                    generated_from=[{"artifact": "timeline", "version": 1},
                                    {"artifact": "render_execution",
                                     "version": 1}])
        rid2 = _make_impact(ws)
        p2 = generate_plan(str(ws), rid2, "timeline")
        # 图变化驱动输出：final 从 transitive 变 direct（impact 报告变化）
        assert rid2 != rid1
        # 拓扑序：render 先于 final（final 依赖 render 产物，双版本边下同层）
        assert [s["target"] for s in p2["steps"]] == ["render_execution",
                                                      "final_artifact"]
        # 移除 render 对 timeline 的依赖边 → 影响集合变 → steps 自动变化
        store.write("render_execution", {"chapters": []},
                    generated_from=[])
        rid3 = _make_impact(ws)
        p3 = generate_plan(str(ws), rid3, "timeline")
        assert [s["target"] for s in p3["steps"]] == ["final_artifact"]


# ── F3 Runtime Validity ──────────────────────────────────────────

class TestF3RuntimeValidity:
    def test_steps_from_capability_registry(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        rid = _make_impact(ws)
        plan = generate_plan(str(ws), rid, "timeline")
        for s in plan["steps"]:
            assert s["action"] in CAPABILITY_REGISTRY.values()

    def test_unknown_capability_not_fabricated(self, tmp_path):
        ws = tmp_path / "ws"
        store = ArtifactStore(str(ws))
        store.write("audio_manifest", {"chapters": []})
        store.write("timeline", {"tracks": []},
                    generated_from=[{"artifact": "audio_manifest",
                                     "version": 1}])
        # 不受 registry 覆盖的 artifact 作为 source 的下游（自定义资产）
        store.write("weird_asset", {"x": 1},
                    generated_from=[{"artifact": "timeline", "version": 1}])
        rid = _make_impact(ws)
        plan = generate_plan(str(ws), rid, "timeline")
        weird = [s for s in plan["steps"] if s["target"] == "weird_asset"]
        assert len(weird) == 1
        assert weird[0]["action"] == UNKNOWN_CAPABILITY
        assert weird[0]["reason"] != ""

    def test_reason_is_dependency_not_quality(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        rid = _make_impact(ws)
        plan = generate_plan(str(ws), rid, "timeline")
        for s in plan["steps"]:
            assert "quality" not in s["reason"].lower()
            assert "poor" not in s["reason"].lower()


# ── F4 No Execution ──────────────────────────────────────────────

class TestF4NoExecution:
    def test_api_plan_endpoints(self, tmp_path, monkeypatch):
        from fastapi.testclient import TestClient
        from src.ui import server
        monkeypatch.setattr("src.ui.script_api.DEFAULT_WS_DIR",
                            str(tmp_path / "ws"))
        _mk_chain(tmp_path / "ws")
        rid = _make_impact(tmp_path / "ws")
        client = TestClient(server.app)
        # 允许：GET /plans + POST /plan
        assert client.get("/api/script/production/plans").json()["plans"] == []
        r = client.post("/api/script/production/plan",
                        json={"impact_report_ref": rid,
                              "source_change": {"artifact": "timeline"}})
        assert r.status_code == 200
        assert r.json()["plan_id"] == "plan_001"
        assert client.get("/api/script/production/plans").json()["plans"][0]["plan_id"] == "plan_001"
        # 禁止：无 apply / run 动作端点
        assert client.post("/api/script/production/plan/apply").status_code in (404, 405)
        assert client.post("/api/script/production/plan/run").status_code in (404, 405)

    def test_plan_requires_existing_impact(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        with pytest.raises(ValueError):
            generate_plan(str(ws), "impact_999", "timeline")
        with pytest.raises(ValueError):
            generate_plan(str(ws), "impact_001", "nonexistent")


# ── Snapshot（C-059）─────────────────────────────────────────────

class TestSnapshot:
    def test_plans_append_sequentially(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        rid = _make_impact(ws)
        generate_plan(str(ws), rid, "timeline")
        generate_plan(str(ws), rid, "audio_manifest")
        plans = list_plans(str(ws))
        assert [p["plan_id"] for p in plans] == ["plan_001", "plan_002"]
        assert plans[1]["source"] == {"artifact": "audio_manifest",
                                      "version": "v1"}
