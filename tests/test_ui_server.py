"""ui/server.py 冒烟测试 — 投影端点 + 工具薄壳 + SSE 事件桥。"""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agent import mcp_server as tools
from src.ui import server


class _FakeLLM:
    """确定性 LLM：返回固定事实表（flow 测试依赖知识存在；2026-08-04 起无 LLM 不产占位事实）。"""

    def chat(self, *, messages, system, max_tokens=4096):
        import json
        return json.dumps([{"id": "f_001", "statement": "权限模式有六种模式",
                            "source_ref": "§1"}], ensure_ascii=False)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(tools, "_llm", lambda: _FakeLLM())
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


def test_steps_projection_has_visual_intent(client, tmp_path):
    """A-009 字段进投影：步骤卡片/意图预览画布的数据源（key_message/visual_hint/事实/场景类型）。"""
    src = tmp_path / "a.md"
    src.write_text("# 权限模式\n\n六种模式。", encoding="utf-8")
    client.post("/api/tools/collect_material", json={"source_path": str(src)})
    client.post("/api/tools/propose_outline", json={"target_sec": 90})
    client.post("/api/tools/select_outline", json={"version_index": 0, "confirmed": True})
    client.post("/api/tools/write_script", json={})
    state = client.get("/api/state").json()
    s0 = state["steps"][0]
    assert s0["key_message"] and "visual_hint" in s0 and "fact_refs" in s0
    assert s0["scene_type"] in {"statement", "comparison", "code", "flow"}  # Matrix 默认 + 变体降级


def test_scene_projection_step_id_from_edge(client, tmp_path):
    """场景溯源投影：accept 后 scene.step_id = 提案声明的步（预览画布联动依据）。"""
    src = tmp_path / "a.md"
    src.write_text("# 权限模式\n\n六种模式。", encoding="utf-8")
    client.post("/api/tools/collect_material", json={"source_path": str(src)})
    client.post("/api/tools/propose_outline", json={"target_sec": 90})
    client.post("/api/tools/select_outline", json={"version_index": 0, "confirmed": True})
    client.post("/api/tools/write_script", json={})
    p = client.post("/api/tools/propose_scene", json={"step_id": "n_001"}).json()
    assert p["need_user_confirm"]
    r = client.post("/api/tools/accept_scene",
                    json={"proposal_id": p["proposal_id"], "confirmed": True})
    assert r.status_code == 200 and r.json()["ok"]
    state = client.get("/api/state").json()
    assert state["scene"]["step_id"] == "n_001"
    assert state["scene_html"]  # 场景可渲染（画布真实画面）


def test_unknown_tool_404(client):
    r = client.post("/api/tools/__import__", json={})
    assert r.status_code == 404


def test_tool_bad_args_400(client):
    r = client.post("/api/tools/collect_material", json={"bad": 1})
    assert r.status_code == 400


def test_events_endpoint_registered(client):
    routes = {r.path for r in server.app.routes if hasattr(r, "path")}
    assert "/api/events" in routes
    assert "/api/state" in routes


def test_events_queue_has_proposal(client, tmp_path):
    """工具调用 → 事件入队（SSE 无限流在 TestClient 下无法流式断言，浏览器实测）。"""
    src = tmp_path / "a.md"
    src.write_text("# 主题\n\n正文。", encoding="utf-8")
    client.post("/api/tools/collect_material", json={"source_path": str(src)})
    client.post("/api/tools/propose_outline", json={"target_sec": 90})
    assert any(e["type"] == "ProposalCreated" for e in server._events)


def test_outline_projection_structured(client, tmp_path):
    """2026-08-04 裁决：投影补全——大纲定稿后完整字段可读（修复"选定后无法查看"）。"""
    src = tmp_path / "a.md"
    src.write_text("# 权限模式\n\n六种模式。", encoding="utf-8")
    client.post("/api/tools/collect_material", json={"source_path": str(src)})
    client.post("/api/tools/propose_outline",
                json={"target_sec": 90, "strategy": "由浅入深"})
    assert client.get("/api/state").json()["outline"] is None  # 会话态：未选不落资产
    client.post("/api/tools/select_outline", json={"version_index": 0, "confirmed": True})
    state = client.get("/api/state").json()
    assert "outline_chapters" not in state  # 旧字符串数组字段移除
    oc = state["outline"]
    assert oc["title"] and oc["total_duration_sec"] == 90
    assert "hook" in oc and "contrarian" in oc  # 模板降级为空串，字段结构存在
    assert len(oc["chapters"]) == 3
    ch = oc["chapters"][0]
    assert ch["title"] and ch["purpose"] and ch["duration_sec"] > 0
    assert "fact_refs" in ch  # 溯源保留（防编造链可见）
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


def test_material_api_upload_file(client, tmp_path):
    """C-038 B1：POST /api/material 文件上传 → material 资产（source=文件名，无路径）。"""
    r = client.post("/api/material",
                    files={"file": ("权限教程.md", "# 权限模式\n\n六种模式。", "text/markdown")})
    assert r.status_code == 200 and r.json()["ok"]
    mat = client.get("/api/state").json()["assets"]
    assert any(a["artifact_id"] == "material" for a in mat)
    doc = server._store().read("material")
    assert doc["content"]["materials"][0]["source"] == "权限教程.md"  # source_reference=文件名
    assert "tmp" not in doc["content"]["materials"][0]["source"]  # 工程路径不泄漏
    assert doc["content"]["materials"][0]["source_type"] == "file"
    assert doc["content"]["materials"][0]["collected_at"]
    assert (server._store().root / "assets" / "权限教程.md").exists()  # 素材池保留


def test_material_api_url_collect(client, tmp_path, monkeypatch):
    """C-038 B1：POST /api/material URL（github）→ source=url，临时区清理。"""
    from src.services import materialize
    src = tmp_path / "repo"
    src.mkdir()
    (src / "README.md").write_text("# 权限模式\n\n六种模式说明。", encoding="utf-8")

    def fake_fetch(url, dest_dir):
        import shutil
        target = dest_dir / "repo"
        shutil.copytree(src, target)
        return target, "github"

    monkeypatch.setattr(materialize, "_fetch_from_url", fake_fetch)
    r = client.post("/api/material", data={"url": "https://github.com/friend/repo"})
    assert r.status_code == 200 and r.json()["ok"]
    doc = server._store().read("material")
    assert doc["content"]["materials"][0]["source"] == "https://github.com/friend/repo"
    assert doc["content"]["materials"][0]["source_type"] == "github"
    assert not (server._store().root / "assets" / "imports" / "repo").exists()


def test_material_api_returns_pending_extraction(client, tmp_path):
    """后台提取：收集立即返回 extraction=pending + material 落盘（不等 LLM）。

    知识是否已由后台任务写完不在此断言（无 LLM 时 fallback 立即完成、
    有 LLM 时数秒后才写——时序由服务层 extract_knowledge 测试覆盖）。
    """
    r = client.post("/api/material",
                    files={"file": ("quick.md", "# 快速素材\n\n内容。", "text/markdown")})
    assert r.status_code == 200 and r.json()["ok"]
    body = r.json()
    assert body["extraction"] == "pending" and body["material_id"] == "mat_001"
    doc = server._store().read("material")
    assert doc["content"]["materials"][0]["id"] == "mat_001"  # 收集即落盘，不等 LLM


def test_material_api_requires_input(client):
    r = client.post("/api/material", data={"url": ""})
    assert r.status_code == 400 and "url 或 file" in r.json()["error"]


def test_material_api_failure_no_asset(client, monkeypatch):
    """C-038：URL 收集失败 → 400 + 不落资产。"""
    from src.services import materialize

    def boom(url, dest_dir):
        raise ValueError("无法访问该地址（网络不可达或超时）")

    monkeypatch.setattr(materialize, "_fetch_from_url", boom)
    r = client.post("/api/material", data={"url": "https://example.com/x.md"})
    assert r.status_code == 400
    assert server._store().read("material") is None


# ── 知识提取状态（2026-08-04：失败态显式 + 重试 + 知识全文投影）──

def _wait_extraction(store, material_id, timeout=5.0):
    """轮询素材提取状态直到离开 pending（后台任务异步完成）。"""
    import time
    deadline = time.time() + timeout
    while time.time() < deadline:
        doc = store.read("material")
        if doc:
            mat = next((m for m in doc["content"]["materials"]
                        if m.get("id") == material_id), None)
            if mat and mat.get("extraction") != "pending":
                return mat
        time.sleep(0.05)
    raise AssertionError("提取状态未在时限内离开 pending")


def test_material_api_retry_flow(client, tmp_path, monkeypatch):
    """重试接口：收集（无 LLM → failed）→ POST /api/material/retry → 后台重跑。"""
    monkeypatch.setattr(tools, "_llm", lambda: None)  # 本测试验证无 LLM 失败态
    r = client.post("/api/material",
                    files={"file": ("quick.md", "# 快速素材\n\n内容。", "text/markdown")})
    assert r.status_code == 200 and r.json()["ok"]
    mat = _wait_extraction(server._store(), "mat_001")
    assert mat["extraction"] == "failed"  # 无 LLM → 失败显式可见（不再占位事实）
    assert mat["extraction_error"]
    assert server._store().read("knowledge") is None  # 失败不产占位事实

    r = client.post("/api/material/retry", json={"material_id": "mat_001"})
    assert r.status_code == 200 and r.json()["ok"]
    assert r.json()["extraction"] == "pending"
    mat = _wait_extraction(server._store(), "mat_001")
    assert mat["extraction"] == "failed"  # 仍无 LLM → 再失败（但接口/链路正常）


def test_material_api_retry_unknown_404(client):
    r = client.post("/api/material/retry", json={"material_id": "mat_999"})
    assert r.status_code == 404


def test_knowledge_facts_projection_full(client, tmp_path, monkeypatch):
    """知识投影：statement 全文不截断 + source_ref + 来源素材标题（审阅前提）。"""
    class FakeLLM:
        def chat(self, *, messages, system, max_tokens=4096):
            import json
            long = "这是一条超过八十个字符的完整事实陈述用于验证投影不再截断显示"
            long = long + long + long  # 明确 > 80 字
            return json.dumps([{"id": "f_001", "statement": long,
                                "source_ref": "README.md §1"}], ensure_ascii=False)

    monkeypatch.setattr(tools, "_llm", lambda: FakeLLM())
    r = client.post("/api/material",
                    files={"file": ("权限教程.md", "# 权限模式\n\n六种模式。", "text/markdown")})
    assert r.status_code == 200 and r.json()["ok"]
    _wait_extraction(server._store(), "mat_001")

    facts = client.get("/api/state").json()["knowledge_facts"]
    assert len(facts) == 1
    assert len(facts[0]["statement"]) > 80  # 全文，不截断
    assert facts[0]["source_ref"] == "README.md §1"
    assert facts[0]["material_title"] == "权限模式"  # 素材标题映射
    assert facts[0]["excluded"] is False
