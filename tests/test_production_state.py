"""production_state 测试 — M7-01 Production State Projection（A-030/C-057）。

验收映射:
  F1 Projection Only: 生成 State 前后 artifact hash unchanged
  F2 No New Truth: 删除 projection 文件，Artifact Graph unchanged
  F3 Single Source: timeline v2 / render v1 → Projection 直接反映
     stale_edges（不重新计算）
  F4 No Quality Leakage: schema 拒绝 health:"good"
  F5 No Action: 只读 GET 投影（无动作端点）
"""

import hashlib
import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.artifacts import ArtifactStore
from src.modules.production_intelligence import project_state
from src.modules.production_intelligence.models import (
    ProductionStateReport,
)

CHAIN = ("audio_manifest", "timeline", "render_execution", "final_artifact")


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _mk_chain(ws: Path) -> ArtifactStore:
    """标准链（C-046 双版本边）：audio_manifest v1 → timeline v1 →
    render_execution v1 → final_artifact v1（final 直连 timeline +
    render 双边）。"""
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


def _state_of(report: dict, aid: str) -> dict:
    return next(a for a in report["artifacts"] if a["type"] == aid)


# ── F4 No Quality Leakage ────────────────────────────────────────

class TestSchema:
    def test_health_field_rejected(self):
        with pytest.raises(ValidationError):
            ProductionStateReport(
                projection_version="0.1", workspace="w",
                generated_at="t", artifacts=[], health="good")

    def test_state_enum_frozen(self):
        with pytest.raises(ValidationError):
            ProductionStateReport(
                projection_version="0.1", workspace="w",
                generated_at="t",
                artifacts=[{"type": "timeline", "ref": "timeline",
                            "version": "v2", "state": "healthy"}])


# ── F1 Projection Only ───────────────────────────────────────────

class TestF1ProjectionOnly:
    def test_projection_does_not_touch_artifacts(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        artifacts = [f"{a}.json" for a in CHAIN]
        before = {f: _sha256(ws / f) for f in artifacts}
        report = project_state(str(ws))
        after = {f: _sha256(ws / f) for f in artifacts}
        assert before == after
        assert report["projection_version"] == "0.1"


# ── F2 No New Truth ──────────────────────────────────────────────

class TestF2NoNewTruth:
    def test_delete_projection_cache_graph_unchanged(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_chain(ws)
        artifacts = [f"{a}.json" for a in CHAIN]
        project_state(str(ws))
        cache = ws / "runtime" / "production_state.json"
        assert cache.exists()
        before = {f: _sha256(ws / f) for f in artifacts}
        cache.unlink()
        after = {f: _sha256(ws / f) for f in artifacts}
        assert before == after
        # 缓存可重建（Derived Cache，非 Source of Truth）
        assert project_state(str(ws))["workspace"] == "ws"


# ── F3 Single Source ─────────────────────────────────────────────

class TestF3SingleSource:
    def test_stale_directly_from_stale_edges(self, tmp_path):
        ws = tmp_path / "ws"
        store = _mk_chain(ws)
        # timeline v2（制造 render/final stale）——不比较 updated_at
        store.write("timeline", {"tracks": []},
                    generated_from=[{"artifact": "audio_manifest",
                                     "version": 1}])
        report = project_state(str(ws))
        tl = _state_of(report, "timeline")
        assert tl["state"] == "current"
        assert tl["version"] == "v2"
        re = _state_of(report, "render_execution")
        assert re["state"] == "stale"
        assert re["stale_reason"] == {"source": "timeline",
                                      "source_version": "v1"}
        fa = _state_of(report, "final_artifact")
        assert fa["state"] == "stale"
        assert fa["stale_reason"] == {"source": "timeline",
                                      "source_version": "v1"}

    def test_missing_chain_artifact(self, tmp_path):
        ws = tmp_path / "ws"
        store = ArtifactStore(str(ws))
        store.write("audio_manifest", {"chapters": []})
        report = project_state(str(ws))
        assert _state_of(report, "timeline")["state"] == "missing"
        assert _state_of(report, "audio_manifest")["state"] == "current"

    def test_unknown_on_corrupt_json(self, tmp_path):
        ws = tmp_path / "ws"
        ws.mkdir(parents=True)
        (ws / "broken_thing.json").write_text("{not json", encoding="utf-8")
        report = project_state(str(ws))
        assert _state_of(report, "broken_thing")["state"] == "unknown"


# ── F5 No Action（只读 GET）──────────────────────────────────────

class TestF5NoAction:
    def test_api_is_readonly_get(self, tmp_path, monkeypatch):
        from fastapi.testclient import TestClient
        from src.ui import server
        monkeypatch.setattr("src.ui.script_api.DEFAULT_WS_DIR", str(tmp_path / "ws"))
        _mk_chain(tmp_path / "ws")
        client = TestClient(server.app)
        r = client.get("/api/script/production/state")
        assert r.status_code == 200
        body = r.json()
        assert body["projection_version"] == "0.1"
        assert any(a["type"] == "final_artifact" for a in body["artifacts"])
        # 无动作端点（F5：不能 Regenerate/Apply/Fix）
        assert client.post("/api/script/production/state").status_code == 405
