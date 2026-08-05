"""impact_report 测试 — M7-02 Production Impact Analysis（A-031/C-058）。

验收映射:
  F1 Projection Only: 生成 Impact 前后 artifact hash unchanged
  F2 Graph Single Source: 修改 fixture 依赖边 → 输出自动变化
     （不手写 expected dependency——实现无硬编码依赖判断）
  F3 Direct/Transitive 正确: timeline → render → final 链 →
     render direct / final transitive
  F4 No Action: API 允许 GET /impact + POST /impact/analyze；
     禁止 POST /impact/apply、/impact/regenerate
  F5 No Quality Leakage: schema 拒绝 risk:"high" / score:90
"""

import hashlib
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.artifacts import ArtifactStore
from src.modules.production_intelligence.impact import (
    analyze_impact,
    list_impact_reports,
)
from src.modules.production_intelligence.models import ImpactReport


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _mk_chain(ws: Path) -> ArtifactStore:
    """链式图（F3 fixture）：timeline → render → final（final 只连
    render——测试 direct/transitive 语义的纯链）。"""
    store = ArtifactStore(str(ws))
    store.write("audio_manifest", {"chapters": []})
    store.write("timeline", {"tracks": []},
                generated_from=[{"artifact": "audio_manifest", "version": 1}])
    store.write("render_execution", {"chapters": []},
                generated_from=[{"artifact": "timeline", "version": 1}])
    store.write("final_artifact", {"output": {}},
                generated_from=[{"artifact": "render_execution", "version": 1}])
    return store


# ── F5 No Quality Leakage ────────────────────────────────────────

class TestSchema:
    def test_risk_field_rejected(self):
        with pytest.raises(ValidationError):
            ImpactReport(
                impact_report_version="0.1",
                source={"artifact": "timeline", "version": "v2"},
                affected=[], unaffected=[], risk="high")

    def test_score_field_rejected(self):
        with pytest.raises(ValidationError):
            ImpactReport(
                impact_report_version="0.1",
                source={"artifact": "timeline", "version": "v2"},
                affected=[], unaffected=[], score=90)

    def test_impact_enum_frozen(self):
        with pytest.raises(ValidationError):
            ImpactReport(
                impact_report_version="0.1",
                source={"artifact": "timeline", "version": "v2"},
                affected=[{"artifact": "render_execution", "version": "v1",
                           "impact": "high"}],
                unaffected=[])


# ── F1 Projection Only ───────────────────────────────────────────

class TestF1ProjectionOnly:
    def test_analyze_does_not_touch_artifacts(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        artifacts = ["audio_manifest.json", "timeline.json",
                     "render_execution.json", "final_artifact.json"]
        before = {f: _sha256(ws / f) for f in artifacts}
        report = analyze_impact(str(ws), "timeline")
        after = {f: _sha256(ws / f) for f in artifacts}
        assert before == after
        assert report["report_id"] == "impact_001"


# ── F2 Graph Single Source ───────────────────────────────────────

class TestF2GraphSingleSource:
    def test_edge_change_alters_output(self, tmp_path):
        ws = tmp_path / "ws"
        store = _mk_chain(ws)
        # 图 1：final 只连 render → final 是 timeline 的 transitive
        r1 = analyze_impact(str(ws), "timeline")
        final1 = next(a for a in r1["affected"]
                      if a["artifact"] == "final_artifact")
        assert final1["impact"] == "transitive"
        # 图 2：给 final 加 timeline 直边（C-046 双版本边）→ 输出自动变化
        store.write("final_artifact", {"output": {}},
                    generated_from=[{"artifact": "timeline", "version": 1},
                                    {"artifact": "render_execution",
                                     "version": 1}])
        r2 = analyze_impact(str(ws), "timeline")
        final2 = next(a for a in r2["affected"]
                      if a["artifact"] == "final_artifact")
        assert final2["impact"] == "direct"
        # 同一输入，图变则输出变（无手写依赖）
        assert [a["impact"] for a in r1["affected"]] != \
               [a["impact"] for a in r2["affected"]]


# ── F3 Direct/Transitive 正确 ────────────────────────────────────

class TestF3DirectTransitive:
    def test_chain_render_direct_final_transitive(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        report = analyze_impact(str(ws), "timeline")
        by_name = {a["artifact"]: a for a in report["affected"]}
        assert set(by_name) == {"render_execution", "final_artifact"}
        assert by_name["render_execution"]["impact"] == "direct"
        assert by_name["render_execution"]["version"] == "v1"
        assert by_name["final_artifact"]["impact"] == "transitive"
        # unaffected = 不在依赖链上（audio_manifest；source 自身不列）
        un = {a["artifact"] for a in report["unaffected"]}
        assert un == {"audio_manifest"}
        assert report["source"] == {"artifact": "timeline", "version": "v1"}


# ── F4 No Action ─────────────────────────────────────────────────

class TestF4NoAction:
    def test_api_readonly_and_analyze_only(self, tmp_path, monkeypatch):
        from fastapi.testclient import TestClient
        from src.ui import server
        monkeypatch.setattr("src.ui.script_api.DEFAULT_WS_DIR",
                            str(tmp_path / "ws"))
        _mk_chain(tmp_path / "ws")
        client = TestClient(server.app)
        # 允许：GET /impact（快照列表）+ POST /impact/analyze
        r = client.get("/api/script/production/impact")
        assert r.status_code == 200
        assert r.json()["reports"] == []
        r = client.post("/api/script/production/impact/analyze",
                        json={"source_artifact": {"type": "timeline"}})
        assert r.status_code == 200
        assert r.json()["report_id"] == "impact_001"
        assert client.get("/api/script/production/impact").json()["reports"][0]["report_id"] == "impact_001"
        # 禁止：无 apply / regenerate 动作端点（FastAPI 新版 prefix
        # router 对未注册子路径 POST 返回 405；404/405 均证明端点不存在）
        assert client.post("/api/script/production/impact/apply").status_code in (404, 405)
        assert client.post("/api/script/production/impact/regenerate").status_code in (404, 405)

    def test_analyze_missing_source_rejected(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        with pytest.raises(ValueError):
            analyze_impact(str(ws), "nonexistent")


# ── Snapshot（C-058 ⑦）──────────────────────────────────────────

class TestSnapshot:
    def test_reports_append_sequentially(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        analyze_impact(str(ws), "timeline")
        analyze_impact(str(ws), "audio_manifest")
        reports = list_impact_reports(str(ws))
        assert [r["report_id"] for r in reports] == ["impact_001",
                                                     "impact_002"]
        assert reports[1]["source"] == {"artifact": "audio_manifest",
                                        "version": "v1"}
