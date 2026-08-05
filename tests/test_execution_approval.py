"""execution_approval 测试 — M7-04 Execution Approval（A-033/C-060）。

验收映射:
  F1 Approval 不修改 Artifact: 创建 approval 前后 timeline/render/final
     hash unchanged
  F2 stale rejection: plan 基于 timeline v2 → timeline v3 → approve
     → reject
  F3 user only: schema approved_by:"ai" 必须失败
  F4 runtime reuse: approve 后调用 run_render_execution /
     run_final_composition（不创造新执行引擎）
  F5 separation: 事件顺序 ExecutionApproved → RenderStarted →
     RenderCompleted
"""

import hashlib
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.artifacts import ArtifactStore
from src.modules.production_intelligence.approval import (
    approve_execution,
    create_approval,
    list_approvals,
    reject_approval,
)
from src.modules.production_intelligence.impact import analyze_impact
from src.modules.production_intelligence.models import ExecutionApproval
from src.modules.production_intelligence.planner import generate_plan


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _mk_chain(ws: Path) -> ArtifactStore:
    store = ArtifactStore(str(ws))
    store.write("audio_manifest", {"chapters": []})
    store.write("timeline", {"tracks": []},
                generated_from=[{"artifact": "audio_manifest", "version": 1}])
    store.write("render_execution", {"chapters": []},
                generated_from=[{"artifact": "timeline", "version": 1}])
    store.write("final_artifact", {"output": {}},
                generated_from=[{"artifact": "timeline", "version": 1},
                                {"artifact": "render_execution", "version": 1}])
    return store


def _make_plan(ws: Path, source: str = "timeline") -> str:
    rid = analyze_impact(str(ws), source)["report_id"]
    return generate_plan(str(ws), rid, source)["plan_id"]


# ── F3 user only ─────────────────────────────────────────────────

class TestSchema:
    def test_approved_by_ai_rejected(self):
        with pytest.raises(ValidationError):
            ExecutionApproval(
                plan_ref={"plan_id": "plan_001", "plan_version": "0.1"},
                approved_actions=[], approved_by="ai",
                created_at="t")

    def test_status_enum_frozen(self):
        with pytest.raises(ValidationError):
            ExecutionApproval(
                plan_ref={"plan_id": "plan_001", "plan_version": "0.1"},
                approved_actions=[], approved_by="user",
                created_at="t", status="executed")


# ── F1 Approval 不修改 Artifact ──────────────────────────────────

class TestF1NoArtifactMutation:
    def test_create_approval_does_not_touch_artifacts(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        plan_id = _make_plan(ws)
        artifacts = ["timeline.json", "render_execution.json",
                     "final_artifact.json"]
        before = {f: _sha256(ws / f) for f in artifacts}
        approval = create_approval(str(ws), plan_id)
        after = {f: _sha256(ws / f) for f in artifacts}
        assert before == after
        assert approval["status"] == "pending"
        assert approval["approval_id"] == "approval_001"
        assert approval["approved_by"] == "user"
        assert approval["plan_ref"] == {"plan_id": plan_id,
                                        "plan_version": "0.1"}


# ── F2 stale rejection ───────────────────────────────────────────

class TestF2StaleRejection:
    def test_approve_stale_plan_rejected(self, tmp_path):
        ws = tmp_path / "ws"
        store = _mk_chain(ws)
        plan_id = _make_plan(ws)  # plan 基于 timeline v1
        # timeline v2（plan 变 stale）
        store.write("timeline", {"tracks": []},
                    generated_from=[{"artifact": "audio_manifest",
                                     "version": 1}])
        approval = create_approval(str(ws), plan_id)
        with pytest.raises(ValueError, match="stale approval rejected"):
            approve_execution(str(ws), approval["approval_id"])
        # approval 转 rejected；timeline 不变
        view = list_approvals(str(ws))
        assert view[0]["status"] == "rejected"
        assert store.read("timeline")["version"] == 2
        assert store.current_version("render_execution") == 1  # 未执行

    def test_approve_current_plan_ok(self, tmp_path, monkeypatch):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        plan_id = _make_plan(ws)
        approval = create_approval(str(ws), plan_id)
        from src.modules import script_pipeline as sp
        monkeypatch.setattr(sp.workspace.ScriptWorkspace, "run_render_execution",
                            lambda self: {"ok": True})
        monkeypatch.setattr(sp.workspace.ScriptWorkspace, "run_final_composition",
                            lambda self: {"ok": True})
        assert approve_execution(str(ws), approval["approval_id"])["status"] == "approved"


# ── F4 runtime reuse ─────────────────────────────────────────────

class TestF4RuntimeReuse:
    def test_approve_triggers_existing_runtime(self, tmp_path, monkeypatch):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        plan_id = _make_plan(ws)
        approval = create_approval(str(ws), plan_id)
        calls = []
        from src.modules import script_pipeline as sp
        # 拦截 ScriptWorkspace 的 run_*——验证复用既有 runtime 而非新引擎
        monkeypatch.setattr(sp.workspace.ScriptWorkspace, "run_render_execution",
                            lambda self: calls.append("run_render_execution") or {"ok": True})
        monkeypatch.setattr(sp.workspace.ScriptWorkspace, "run_final_composition",
                            lambda self: calls.append("run_final_composition") or {"ok": True})
        result = approve_execution(str(ws), approval["approval_id"])
        assert calls == ["run_render_execution", "run_final_composition"]  # 拓扑序
        assert result["executed"] == [
            {"target": "render_execution", "action": "run_render_execution"},
            {"target": "final_artifact", "action": "run_final_composition"}]


# ── F5 separation（事件顺序）─────────────────────────────────────

class TestF5Separation:
    def test_event_order(self, tmp_path, monkeypatch):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        plan_id = _make_plan(ws)
        approval = create_approval(str(ws), plan_id)
        from src.ui import events
        from src.modules import script_pipeline as sp
        monkeypatch.setattr(sp.workspace.ScriptWorkspace, "run_render_execution",
                            lambda self: {"ok": True})
        monkeypatch.setattr(sp.workspace.ScriptWorkspace, "run_final_composition",
                            lambda self: {"ok": True})
        events._events.clear()
        approve_execution(str(ws), approval["approval_id"])
        seq = [e["type"] for e in events._events]
        assert seq == ["ExecutionApproved", "RenderStarted",
                       "RenderCompleted", "RenderStarted",
                       "RenderCompleted"]
        # 无 RenderCompleted 直接跟在 ExecutionApproved 后（每步 Runtime
        # 自己产生 Started → Completed）
        assert seq[1] == "RenderStarted"


# ── Reject（C-060 状态机）───────────────────────────────────────

class TestReject:
    def test_reject_pending_no_changes(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        plan_id = _make_plan(ws)
        approval = create_approval(str(ws), plan_id)
        store = ArtifactStore(str(ws))
        v_before = store.current_version("render_execution")
        result = reject_approval(str(ws), approval["approval_id"])
        assert result["status"] == "rejected"
        assert store.current_version("render_execution") == v_before

    def test_approve_twice_rejected(self, tmp_path, monkeypatch):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        plan_id = _make_plan(ws)
        approval = create_approval(str(ws), plan_id)
        from src.modules import script_pipeline as sp
        monkeypatch.setattr(sp.workspace.ScriptWorkspace, "run_render_execution",
                            lambda self: {"ok": True})
        monkeypatch.setattr(sp.workspace.ScriptWorkspace, "run_final_composition",
                            lambda self: {"ok": True})
        approve_execution(str(ws), approval["approval_id"])
        with pytest.raises(ValueError, match="非 pending"):
            approve_execution(str(ws), approval["approval_id"])
