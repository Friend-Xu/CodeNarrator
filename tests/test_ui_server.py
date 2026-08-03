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
    assert data["voice_identity"] is None  # M3 Phase 2：无身份 → None
    assert data["visual_direction"] is None
    assert data["review_queue"]["required_review"] == []  # M3 Phase 3 三区域
    assert data["review_queue"]["decision_history"] == []


def test_review_queue_after_accept(client, tmp_path):
    """M3 Phase 3：accept 后 required_review 减少、decision_history 出现。"""
    src = tmp_path / "a.md"
    src.write_text("# 权限模式\n\n六种模式。", encoding="utf-8")
    client.post("/api/tools/collect_material", json={"source_path": str(src)})
    client.post("/api/tools/propose_outline", json={"target_sec": 90})
    state = client.get("/api/state").json()
    assert len(state["review_queue"]["required_review"]) >= 1
    assert state["review_queue"]["decision_history"] == []

    client.post("/api/tools/select_outline", json={"version_index": 0, "confirmed": True})
    state = client.get("/api/state").json()
    hist = state["review_queue"]["decision_history"]
    assert len(hist) == 1
    assert hist[0]["proposal"] and hist[0]["origin"] == "human"
    assert hist[0]["action"] == "accepted"


def test_voice_visual_projection(client, tmp_path):
    """M3 Phase 2：accept 后 /api/state 暴露 voice_identity / visual_direction。"""
    client.post("/api/tools/propose_voice_identity", json={})
    client.post("/api/tools/accept_voice_identity",
                json={"proposal_id": "cr_voice_identity", "voice_id": "zh-CN-YunxiNeural", "confirmed": True})
    state = client.get("/api/state").json()
    assert state["voice_identity"]["identity"]["voice_id"] == "zh-CN-YunxiNeural"

    src = tmp_path / "a.md"
    src.write_text("# 主题\n\n正文。", encoding="utf-8")
    client.post("/api/tools/collect_material", json={"source_path": str(src)})
    client.post("/api/tools/propose_outline", json={"target_sec": 90})
    client.post("/api/tools/select_outline", json={"version_index": 0, "confirmed": True})
    client.post("/api/tools/write_script", json={})
    p = client.post("/api/tools/propose_scene", json={"step_id": "n_001"}).json()
    client.post("/api/tools/accept_scene", json={"proposal_id": p["proposal_id"], "confirmed": True})
    client.post("/api/tools/propose_visual_direction", json={})
    client.post("/api/tools/accept_visual_direction",
                json={"proposal_id": "cr_visual_direction", "style": "minimal", "confirmed": True})
    state = client.get("/api/state").json()
    assert state["visual_direction"]["style"] == "minimal"


def test_quality_projection_in_state(client, tmp_path):
    """Q-004：evaluate_quality 后 /api/state 暴露 quality 观察（无 score/level）。"""
    src = tmp_path / "a.md"
    src.write_text("# 权限模式\n\n六种模式。", encoding="utf-8")
    client.post("/api/tools/collect_material", json={"source_path": str(src)})
    client.post("/api/tools/propose_outline", json={"target_sec": 90})
    client.post("/api/tools/select_outline", json={"version_index": 0, "confirmed": True})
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
    client.post("/api/tools/select_outline", json={"version_index": 0, "confirmed": True})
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


def test_human_tool_requires_confirmed(client):
    """C-037 §6 执行拦截（M3 Phase 4）：human 工具无 confirmed → 403。"""
    r = client.post("/api/tools/approve_step", json={"step_id": "n_001"})
    assert r.status_code == 403
    assert "confirmed" in r.json()["error"]
    # public 工具不受拦截
    r = client.post("/api/tools/propose_scene", json={"step_id": "n_001"})
    assert r.status_code == 200


def test_human_tool_passes_with_confirmed(client):
    """confirmed: true → 放行（UI 确认流显式声明）。"""
    from src.core.artifacts import ArtifactStore
    store = ArtifactStore(str(server._store().root))
    store.write("script", {"title": "t", "chapters": [{
        "id": "c1", "title": "c", "purpose": "p", "duration_sec": 30,
        "steps": [{"id": "n_001",
                   "purpose": {"intent": "explain", "key_message": "k"},
                   "narration": "x", "duration_sec": 8, "visual_hint": "卡"}]}]})
    r = client.post("/api/tools/approve_step",
                    json={"step_id": "n_001", "confirmed": True})
    assert r.status_code == 200 and r.json()["ok"]
    sc = store.read("script")
    assert sc["content"]["chapters"][0]["steps"][0]["status"] == "approved"
