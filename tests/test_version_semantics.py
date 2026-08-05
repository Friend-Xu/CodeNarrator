"""version semantics 测试 — C-087（ADR-001 翻译为验收条件）。

验收映射:
  A1 modification → timeline 版本 +1 且 versions 快照集完整
  A2 script/audio/render/final 声明 source_version
  A3 构造 source_version 不匹配 → stale（valid but outdated projection）
  A4 rollback = 创建新版本（parent/rollback_target/operation），历史不可变
  A5 回归（全量测试覆盖）
"""

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agent import mcp_server as tools
from src.ui import server
from tests.test_script_api import (
    _build_production_chain,
    FakeLLM,
    RecordingProvider,
    _HOOK,
    _SHOT,
    _SPLIT,
)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(tools, "_llm", lambda: None)
    monkeypatch.setattr("src.ui.script_api.DEFAULT_WS_DIR",
                        str(tmp_path / "script_ws"))
    monkeypatch.setattr("src.modules.axis_planner.planner.create_planning_provider",
                        lambda: RecordingProvider([_SPLIT, _HOOK, _SHOT]))
    server._events.clear()
    return TestClient(server.app)


def _prod(client) -> dict:
    return client.get("/api/script/workspace").json()["production"]


# ── A1 modification → timeline 版本 +1 + 快照集 ─────────────────

class TestA1ModificationBumpsTimeline:
    def test_approve_bumps_timeline_with_snapshots(self, client, tmp_path,
                                                   monkeypatch):
        monkeypatch.setattr("src.llm.factory.create_planning_provider",
                            lambda: FakeLLM())
        monkeypatch.setattr("src.ui.script_api._llm_available", lambda: True)
        _build_production_chain(client, tmp_path)
        assert _prod(client)["timeline"]["version"] == 1
        # 修改 → 批准（script v2）→ 重跑生产链 → timeline v2
        r = client.post("/api/script/modification/propose",
                        json={"intent": "把 Agent 部分讲浅一点"})
        pid = r.json()["proposal"]["proposal_id"]
        assert client.post(f"/api/script/modification/{pid}/approve").status_code == 200
        _build_production_chain(client, tmp_path)  # 重跑（模板模式，版本再 bump）
        p = _prod(client)
        assert p["timeline"]["version"] == 2          # A1：timeline 版本 +1
        ws = Path(tmp_path / "script_ws")
        from src.utils.file_io import read_json
        assert (ws / "versions" / "timeline_v2.json").exists()
        assert (ws / "versions" / "audio_manifest_v2.json").exists()
        # script 版本化：v1 快照（修改前内容 immutable）+ 根 = v2（Version
        # Boundary Rule：script 变化随 timeline 版本表达，不独立计数）
        assert (ws / "planning" / "script.versions" / "v1.json").exists()
        assert read_json(str(ws / "runtime" / "script_version.json"))["version"] == 2
        v1_snap = read_json(str(ws / "planning" / "script.versions" / "v1.json"))
        cur = read_json(str(ws / "planning" / "script.json"))
        assert v1_snap["sections"] != cur["sections"]


# ── A2 source_version 声明 ──────────────────────────────────────

class TestA2SourceVersion:
    def test_derived_artifacts_declare_source(self, client, tmp_path):
        _build_production_chain(client, tmp_path)
        p = _prod(client)
        # render/audio 声明 source_version（Timeline IR = 唯一 Source）
        assert p["render"]["source_version"] == "timeline_v1"
        assert p["audio"]["source_version"] == "timeline_v1"
        assert p["final"]["source_version"] is None   # final 未生成
        # compose 后 final 声明其 source_version（R1：Export 记录基于的版本）
        assert client.post("/api/script/compose").status_code == 200
        p = _prod(client)
        assert p["final"]["source_version"] == "timeline_v1"
        # artifact_version 与 source_version 严格区分（S1 补充）
        assert p["render"]["version"] == 1
        assert p["render"]["source_version"] == "timeline_v1"


# ── A3 stale = valid but outdated projection ────────────────────

class TestA3StaleExplicit:
    def test_old_render_marked_stale(self, client, tmp_path, monkeypatch):
        monkeypatch.setattr("src.llm.factory.create_planning_provider",
                            lambda: FakeLLM())
        monkeypatch.setattr("src.ui.script_api._llm_available", lambda: True)
        _build_production_chain(client, tmp_path)
        # 修改 → 批准 → timeline v2（render 仍引用 v1）
        r = client.post("/api/script/modification/propose",
                        json={"intent": "把 Agent 部分讲浅一点"})
        pid = r.json()["proposal"]["proposal_id"]
        client.post(f"/api/script/modification/{pid}/approve")
        _build_production_chain(client, tmp_path)
        p = _prod(client)
        assert p["timeline"]["version"] == 2
        assert p["render"]["version"] == 1            # render 未重跑
        assert p["render"]["stale"] is True           # A3：显式 stale
        assert p["render"]["source_version"] == "timeline_v1"  # valid but outdated
        # final 引用新 timeline（compose 后）
        assert client.post("/api/script/compose").status_code == 200
        p = _prod(client)
        assert p["final"]["source_version"] == "timeline_v2"


# ── A4 rollback = 创建新版本 ────────────────────────────────────

class TestA4Rollback:
    def test_rollback_creates_new_version(self, client, tmp_path, monkeypatch):
        from src.utils.file_io import read_json
        monkeypatch.setattr("src.llm.factory.create_planning_provider",
                            lambda: FakeLLM())
        monkeypatch.setattr("src.ui.script_api._llm_available", lambda: True)
        _build_production_chain(client, tmp_path)
        ws = Path(tmp_path / "script_ws")
        text1 = read_json(str(ws / "planning" / "script.json")) \
            ["sections"][0]["narration"][0]["text"]
        # v2（修改）
        r = client.post("/api/script/modification/propose",
                        json={"intent": "把 Agent 部分讲浅一点"})
        pid = r.json()["proposal"]["proposal_id"]
        client.post(f"/api/script/modification/{pid}/approve")
        text2 = read_json(str(ws / "planning" / "script.json")) \
            ["sections"][0]["narration"][0]["text"]
        assert text2 != text1
        # rollback → v3（内容 = v1，历史不可变）
        rb = client.post("/api/script/modification/rollback",
                         json={"target_version": 1})
        assert rb.status_code == 200
        meta = read_json(str(ws / "runtime" / "script_version.json"))
        assert meta == {"version": 3, "parent": 2, "operation": "rollback",
                        "rollback_target": 1}
        text3 = read_json(str(ws / "planning" / "script.json")) \
            ["sections"][0]["narration"][0]["text"]
        assert text3 == text1                              # 内容 = v1
        # 历史不可变：v1/v2 快照保留（v3 是当前根，下次修改时落快照）
        assert (ws / "planning" / "script.versions" / "v1.json").exists()
        assert (ws / "planning" / "script.versions" / "v2.json").exists()
        # 版本变化 → audio 重生成信号（checkpoint 清空）
        cp = read_json(str(ws / "runtime" / "checkpoint.json"))
        assert "audio_generate" not in cp["stages"]

    def test_rollback_missing_snapshot(self, client, tmp_path):
        _build_production_chain(client, tmp_path)
        r = client.post("/api/script/modification/rollback",
                        json={"target_version": 99})
        assert r.status_code == 400