"""ui/server.py 冒烟测试 — 投影端点 + 工具薄壳 + SSE 事件桥。"""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agent import mcp_server as tools
from src.ui import server


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(tools, "_llm", lambda: None)
    server._events.clear()
    return TestClient(server.app)


def test_state_projection_empty(client):
    r = client.get("/api/state")
    assert r.status_code == 200
    data = r.json()
    assert data["assets"] == [] and data["steps"] == [] and data["events"] == []
    assert data["subtitle_segments"] == []  # M2 Commit 4 projection 存在
    assert data["quality"] is None  # M2 Commit 5：无快照 → None


def test_quality_projection_in_state(client, tmp_path):
    """Q-004：evaluate_quality 后 /api/state 暴露 quality 观察（无 score/level）。"""
    src = tmp_path / "a.md"
    src.write_text("# 权限模式\n\n六种模式。", encoding="utf-8")
    client.post("/api/tools/collect_material", json={"source_path": str(src)})
    client.post("/api/tools/propose_outline", json={"target_sec": 90})
    client.post("/api/tools/select_outline", json={"version_index": 0})
    client.post("/api/tools/write_script", json={})
    client.post("/api/tools/evaluate_quality", json={"artifact_id": "script"})

    state = client.get("/api/state").json()
    q = state["quality"]
    assert q["artifact_id"] == "script" and q["artifact_version"] == 1
    assert "warning_count" in q and "warnings" in q
    assert "score" not in q and "level" not in q  # observation 非权威


def test_media_serves_srt_for_subtitle(client, tmp_path, monkeypatch):
    """/api/media 允许 subtitle/ 前缀（text/plain）——View SRT 通道。"""
    monkeypatch.setattr(tools, "_tts", lambda: _mk_mock_tts())
    src = tmp_path / "a.md"
    src.write_text("# 主题\n\n正文。", encoding="utf-8")
    client.post("/api/tools/collect_material", json={"source_path": str(src)})
    client.post("/api/tools/propose_outline", json={"target_sec": 90})
    client.post("/api/tools/select_outline", json={"version_index": 0})
    client.post("/api/tools/write_script", json={})
    client.post("/api/tools/generate_audio", json={"step_id": "n_001"})
    client.post("/api/tools/generate_subtitle", json={"step_id": "n_001"})

    state = client.get("/api/state").json()
    sub = state["subtitle_segments"][0]
    assert sub["artifact_id"] == "subtitle_n_001" and sub["segment_count"] >= 1

    r = client.get(f"/api/media/{sub['path']}")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    assert "--> " in r.text  # SRT 时间行


def test_media_rejects_non_media_prefix(client, tmp_path):
    src = tmp_path / "a.md"
    src.write_text("# 主题\n\n正文。", encoding="utf-8")
    client.post("/api/tools/collect_material", json={"source_path": str(src)})
    r = client.get("/api/media/material_requests.json")
    assert r.status_code == 404


def _mk_mock_tts():
    from src.services.audio import MockTTS
    return MockTTS()


def test_tool_call_updates_projection(client, tmp_path):
    src = tmp_path / "a.md"
    src.write_text("# 权限模式\n\n六种模式。", encoding="utf-8")
    r = client.post("/api/tools/collect_material", json={"source_path": str(src)})
    assert r.status_code == 200 and r.json()["ok"]
    state = client.get("/api/state").json()
    assert any(a["artifact_id"] == "material" for a in state["assets"])
    assert "material" not in state["stale_view"]


def test_unknown_tool_404(client):
    r = client.post("/api/tools/__import__", json={})
    assert r.status_code == 404


def test_tool_bad_args_400(client):
    r = client.post("/api/tools/collect_material", json={"bad": 1})
    assert r.status_code == 400


def test_events_endpoint_registered(client):
    routes = {r.path for r in server.app.routes}
    assert "/api/events" in routes
    assert "/api/state" in routes


def test_events_queue_has_proposal(client, tmp_path):
    """工具调用 → 事件入队（SSE 无限流在 TestClient 下无法流式断言，浏览器实测）。"""
    src = tmp_path / "a.md"
    src.write_text("# 主题\n\n正文。", encoding="utf-8")
    client.post("/api/tools/collect_material", json={"source_path": str(src)})
    client.post("/api/tools/propose_outline", json={"target_sec": 90})
    assert any(e["type"] == "ProposalCreated" for e in server._events)
    assert any(e["type"] == "GenerationStarted" for e in server._events)


def test_tool_error_emits_error_event(client):
    r = client.post("/api/tools/propose_scene", json={"step_id": "n_001"})
    assert r.status_code == 200 and not r.json()["ok"]
    assert server._events[-1]["type"] == "ErrorOccurred"
