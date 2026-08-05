"""agent_context 测试 — M8-01 Agent Context Layer（A-035/C-062~063）。

验收映射:
  F1 Read Only: 生成 Context 前后 artifact hash unchanged
  F2 No Duplicate Truth: 删除 Context → Artifact Graph unchanged；
     重新 build 结果一致
  F3 Version Reference: 旧 Context 不自动变化；重新 build 才更新
  F4 No Action Leakage: schema 拒绝 apply:true
  F5 Deterministic: 相同 Artifact Graph 两次 Context hash 相同
  F6 Context Boundary: timeline_patch / execute / approved_by:"ai"
     必须失败（防 Context 演化成隐藏 Runtime API）
  C-063: AgentActionProposal 结构性禁 execute / target_artifact+patch /
     approved_by
"""

import hashlib
import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.artifacts import ArtifactStore
from src.modules.agent_context.builder import build_context, read_context
from src.modules.agent_context.models import (
    AgentActionProposal,
    AgentContext,
)


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _mk_workspace(ws: Path) -> ArtifactStore:
    """最小工作区：timeline + 一个 quality signal + decision log。"""
    store = ArtifactStore(str(ws))
    store.write("timeline", {"tracks": []})
    # quality signal 归档（M6-01 形状）
    d = ws / "quality" / "signals"
    d.mkdir(parents=True, exist_ok=True)
    (d / "signal_001.json").write_text(json.dumps({
        "signal_version": "0.1", "signal_type": "artifact_stale",
        "severity": "warning",
        "target": {"artifact_type": "timeline", "ref": "timeline"},
        "source_artifact": {"type": "timeline", "version": 1},
        "generated_from": [], "evidence": {}}, ensure_ascii=False),
        encoding="utf-8")
    # decision log（M3 C-035 形状）
    (ws / "session").mkdir(parents=True, exist_ok=True)
    (ws / "session" / "decision_log.jsonl").write_text(
        json.dumps({"id": "decision_123", "proposal": "p1",
                    "origin": "human", "action": "accepted", "ts": 1},
                   ensure_ascii=False) + "\n", encoding="utf-8")
    return store


# ── F4 No Action Leakage / F6 Context Boundary ──────────────────

class TestContextBoundary:
    def test_apply_rejected(self):
        with pytest.raises(ValidationError):
            AgentContext(
                context_version="0.1",
                project={"workspace_id": "w"},
                production_state={"artifact": "production_state",
                                  "version": "001"},
                quality={"signals_ref": []}, impact={"reports_ref": []},
                regeneration={"plans_ref": []},
                capabilities={"related": []},
                decision_log_ref={"latest": ""}, apply=True)

    def test_execute_rejected(self):
        with pytest.raises(ValidationError):
            AgentContext(
                context_version="0.1",
                project={"workspace_id": "w"},
                production_state={"artifact": "production_state",
                                  "version": "001"},
                quality={"signals_ref": []}, impact={"reports_ref": []},
                regeneration={"plans_ref": []},
                capabilities={"related": []},
                decision_log_ref={"latest": ""}, execute=True)

    def test_timeline_patch_and_approved_by_rejected(self):
        with pytest.raises(ValidationError):
            AgentContext(
                context_version="0.1",
                project={"workspace_id": "w"},
                production_state={"artifact": "production_state",
                                  "version": "001"},
                quality={"signals_ref": []}, impact={"reports_ref": []},
                regeneration={"plans_ref": []},
                capabilities={"related": []},
                decision_log_ref={"latest": ""},
                timeline_patch={}, approved_by="ai")

    def test_available_actions_rejected(self):
        """C-062 ④：related_capabilities ≠ available_actions。"""
        with pytest.raises(ValidationError):
            AgentContext(
                context_version="0.1",
                project={"workspace_id": "w"},
                production_state={"artifact": "production_state",
                                  "version": "001"},
                quality={"signals_ref": []}, impact={"reports_ref": []},
                regeneration={"plans_ref": []},
                capabilities={"related": []},
                decision_log_ref={"latest": ""},
                available_actions=["execute_render"])


# ── C-063 AgentActionProposal 边界 ──────────────────────────────

class TestAgentActionProposal:
    def test_execute_rejected(self):
        with pytest.raises(ValidationError):
            AgentActionProposal(type="regenerate_request",
                                reason=["timeline changed"],
                                context_ref={"impact_report": "impact_003"},
                                suggested_capability=["render_execution"],
                                execute=True)

    def test_target_artifact_patch_rejected(self):
        with pytest.raises(ValidationError):
            AgentActionProposal(type="regenerate_request",
                                reason=["timeline changed"],
                                context_ref={},
                                suggested_capability=[],
                                target_artifact="timeline", patch={})

    def test_approved_by_rejected(self):
        with pytest.raises(ValidationError):
            AgentActionProposal(type="regenerate_request",
                                reason=["timeline changed"],
                                context_ref={},
                                suggested_capability=[],
                                approved_by="ai")

    def test_valid_proposal(self):
        p = AgentActionProposal(
            type="regenerate_request",
            reason=["timeline changed", "render stale"],
            context_ref={"impact_report": "impact_003"},
            suggested_capability=["render_execution"])
        assert p.version == "0.1"
        assert "execute" not in p.model_dump()


# ── F1 Read Only ────────────────────────────────────────────────

class TestF1ReadOnly:
    def test_build_does_not_touch_artifacts(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        artifacts = ["timeline.json"]
        before = {f: _sha256(ws / f) for f in artifacts}
        ctx = build_context(str(ws))
        after = {f: _sha256(ws / f) for f in artifacts}
        assert before == after
        assert ctx["context_version"] == "0.1"


# ── F2 No Duplicate Truth / F3 Version Reference ────────────────

class TestNoDuplicateTruth:
    def test_delete_cache_rebuild_identical(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        artifacts = ["timeline.json"]
        c1 = build_context(str(ws))
        cache = ws / "runtime" / "agent_context.json"
        assert cache.exists()
        before = {f: _sha256(ws / f) for f in artifacts}
        cache.unlink()
        after = {f: _sha256(ws / f) for f in artifacts}
        assert before == after  # 删除 Context 不影响 Graph
        c2 = build_context(str(ws))
        assert c1 == c2  # 重新 build 结果一致
        assert read_context(str(ws)) == c2

    def test_old_context_not_auto_updated(self, tmp_path):
        """F3：旧 Context 不自动变化——只有重新 build 才更新。"""
        ws = tmp_path / "ws"
        store = _mk_workspace(ws)
        c1 = build_context(str(ws))
        assert c1["quality"]["signals_ref"] == ["signal_001"]
        # 新 signal 归档——旧 Context 文件不变
        d = ws / "quality" / "signals"
        (d / "signal_002.json").write_text(json.dumps({
            "signal_version": "0.1", "signal_type": "x",
            "severity": "warning",
            "target": {"artifact_type": "timeline", "ref": "timeline"},
            "source_artifact": {"type": "timeline", "version": 1},
            "generated_from": [], "evidence": {}}, ensure_ascii=False),
            encoding="utf-8")
        cached = json.loads((ws / "runtime" / "agent_context.json")
                            .read_text(encoding="utf-8"))
        assert cached["quality"]["signals_ref"] == ["signal_001"]  # 旧快照
        c2 = build_context(str(ws))
        assert c2["quality"]["signals_ref"] == ["signal_001", "signal_002"]


# ── F5 Deterministic ────────────────────────────────────────────

class TestDeterministic:
    def test_same_graph_same_hash(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        build_context(str(ws))
        h1 = _sha256(ws / "runtime" / "agent_context.json")
        c1 = build_context(str(ws))
        h2 = _sha256(ws / "runtime" / "agent_context.json")
        assert h1 == h2  # 相同 Graph → 相同 hash（无时间戳字段）


# ── 内容正确性（引用不复制事实）─────────────────────────────────

class TestContent:
    def test_refs_not_content(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        ctx = build_context(str(ws))
        assert ctx["project"] == {"workspace_id": "ws"}
        assert ctx["production_state"] == {"artifact": "production_state",
                                           "version": "001"}
        assert ctx["quality"] == {"signals_ref": ["signal_001"]}
        assert ctx["decision_log_ref"] == {"latest": "decision_123"}
        # 无内容副本（不复制 timeline 事实）
        body = json.dumps(ctx)
        assert "tracks" not in body
        # capabilities = related（非 available_actions）
        assert "related" in ctx["capabilities"]
        assert "available_actions" not in ctx
