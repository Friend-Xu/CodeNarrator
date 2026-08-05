"""explanation 测试 — M8-02 Production Explanation Engine（A-036/C-064）。

验收映射:
  F1 Read Only: 生成 Explanation 前后 Artifact hash 不变
  F2 Source Trace: 每条 cause 绑定 EvidenceReference（句子级追溯）
  F3 No Fact Creation: 修改 Context → Explanation 必须变化
     （不缓存自己的事实）
  F4 No Action Leakage: schema 拒绝 execute:true
  F5 Deterministic: 相同 Context 输出相同 Explanation
  F6 Boundary: 拒绝 recommendation / action（C-064 ②③）
"""

import hashlib
import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.artifacts import ArtifactStore
from src.modules.explanation.engine import explain
from src.modules.explanation.models import Explanation


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _mk_workspace(ws: Path) -> ArtifactStore:
    """链式图 + timeline v2（render/final stale）+ quality signal。"""
    store = ArtifactStore(str(ws))
    store.write("audio_manifest", {"chapters": []})
    store.write("timeline", {"tracks": []},
                generated_from=[{"artifact": "audio_manifest", "version": 1}])
    store.write("render_execution", {"chapters": []},
                generated_from=[{"artifact": "timeline", "version": 1}])
    store.write("final_artifact", {"output": {}},
                generated_from=[{"artifact": "timeline", "version": 1},
                                {"artifact": "render_execution", "version": 1}])
    # timeline v2 → render/final stale
    store.write("timeline", {"tracks": []},
                generated_from=[{"artifact": "audio_manifest", "version": 1}])
    # quality signal（final 相关）
    d = ws / "quality" / "signals"
    d.mkdir(parents=True, exist_ok=True)
    (d / "signal_001.json").write_text(json.dumps({
        "signal_version": "0.1", "signal_type": "artifact_stale",
        "severity": "warning",
        "target": {"artifact_type": "final_artifact", "ref": "final_artifact"},
        "source_artifact": {"type": "final_artifact", "version": 1},
        "generated_from": [], "evidence": {}}, ensure_ascii=False),
        encoding="utf-8")
    return store


# ── F4 No Action Leakage / F6 Boundary ──────────────────────────

class TestSchemaBoundary:
    def test_execute_rejected(self):
        with pytest.raises(ValidationError):
            Explanation(
                explanation_version="0.1",
                source_context={},
                subject={"artifact": "final_artifact", "version": "v1"},
                cause=["x"], evidence=[], narrative="n", execute=True)

    def test_recommendation_rejected(self):
        with pytest.raises(ValidationError):
            Explanation(
                explanation_version="0.1",
                source_context={},
                subject={"artifact": "final_artifact", "version": "v1"},
                cause=["x"], evidence=[], narrative="n",
                recommendation="render again")

    def test_action_rejected(self):
        with pytest.raises(ValidationError):
            Explanation(
                explanation_version="0.1",
                source_context={},
                subject={"artifact": "final_artifact", "version": "v1"},
                cause=["x"], evidence=[], narrative="n",
                action="execute_render")

    def test_confidence_rejected(self):
        with pytest.raises(ValidationError):
            Explanation(
                explanation_version="0.1",
                source_context={},
                subject={"artifact": "final_artifact", "version": "v1"},
                cause=["x"], evidence=[], narrative="n", confidence=0.9)


# ── F1 Read Only ────────────────────────────────────────────────

class TestF1ReadOnly:
    def test_explain_does_not_touch_artifacts(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        artifacts = ["timeline.json", "render_execution.json",
                     "final_artifact.json"]
        before = {f: _sha256(ws / f) for f in artifacts}
        exp = explain(str(ws), "final_artifact")
        after = {f: _sha256(ws / f) for f in artifacts}
        assert before == after
        assert exp["explanation_version"] == "0.1"


# ── F2 Source Trace ─────────────────────────────────────────────

class TestF2SourceTrace:
    def test_every_cause_has_evidence(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        exp = explain(str(ws), "final_artifact")
        assert len(exp["cause"]) >= 2  # stale + quality signal
        assert len(exp["evidence"]) == len(exp["cause"])
        for ev in exp["evidence"]:
            assert ev["source"] in ("artifact_graph", "quality_signal",
                                    "impact_report", "regeneration_plan")
            assert ev["ref"]
            assert ev["detail"]
        # stale 原因与证据 ref 一致（句子级追溯）
        stale_ev = [ev for ev in exp["evidence"]
                    if ev["source"] == "artifact_graph"]
        assert stale_ev and stale_ev[0]["ref"] == "final_artifact"


# ── F3 No Fact Creation ─────────────────────────────────────────

class TestF3NoFactCreation:
    def test_context_change_changes_explanation(self, tmp_path):
        ws = tmp_path / "ws"
        store = _mk_workspace(ws)
        e1 = explain(str(ws), "final_artifact")
        assert any("timeline v1 → v2" in c for c in e1["cause"])
        # 修复：final 边更新到当前版本（timeline v2 + render v1）→ 不再 stale
        store.write("final_artifact", {"output": {}},
                    generated_from=[{"artifact": "timeline", "version": 2},
                                    {"artifact": "render_execution",
                                     "version": 1}])
        e2 = explain(str(ws), "final_artifact")
        # 不缓存自己的事实——Context 变化 → Explanation 变化
        assert e1["cause"] != e2["cause"]
        assert not any("timeline v1 → v2" in c for c in e2["cause"])


# ── F5 Deterministic ────────────────────────────────────────────

class TestF5Deterministic:
    def test_same_context_same_output(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        e1 = explain(str(ws), "final_artifact")
        e2 = explain(str(ws), "final_artifact")
        assert e1 == e2


# ── 内容正确性（narrative 是解释不是行动）────────────────────────

class TestContent:
    def test_narrative_explains_not_commands(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        exp = explain(str(ws), "final_artifact")
        n = exp["narrative"]
        assert "需要重新生成" in n
        assert "原因" in n and "证据" in n
        # 无行动/推荐措辞
        for bad in ("建议立即", "执行 render", "修改 timeline"):
            assert bad not in n
        assert exp["subject"] == {"artifact": "final_artifact",
                                  "version": "v1"}
        assert exp["source_context"] == {"artifact": "agent_context",
                                         "version": "001"}
