"""script_api.py 测试 — A-012 剧本工作台（投影 + 动作薄壳）。"""

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agent import mcp_server as tools
from src.ui import server


class RecordingProvider:
    """每次 create_planning_provider 调用返回新实例（每轮管线各 3 次调用）。"""

    def __init__(self, responses):
        self.responses = list(responses)

    def chat(self, *, messages, system, max_tokens):
        return self.responses.pop(0)


_SPLIT = json.dumps({
    "title": "测试", "chapters": [{"id": "ch_01", "title": "章节一", "nodes": [
        {"id": "n_001", "chapter_id": "ch_01", "purpose": "权限模式概述",
         "narration_text": "六种模式控制 Agent 访问。", "duration_sec": 8}]}]},
    ensure_ascii=False)
_HOOK = json.dumps({"hooks": [{"node_id": "n_001", "hook": "你知道有几种吗？",
                               "payoff": "六种。", "hook_resolved_at": "n_002"}]},
                   ensure_ascii=False)
_SHOT = json.dumps({"shots": []}, ensure_ascii=False)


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


def test_presets_list(client):
    r = client.get("/api/script/presets")
    assert r.status_code == 200
    ids = {p["preset_id"] for p in r.json()["presets"]}
    assert ids == {"technical_explainer", "documentary_story", "casual_creator"}


def test_workspace_empty_projection(client):
    r = client.get("/api/script/workspace")
    assert r.status_code == 200
    assert r.json()["exists"] is False


def test_create_workspace_full_projection(client):
    r = client.post("/api/script/workspace",
                    files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                    data={"preset": "documentary_story@1"})
    assert r.status_code == 200
    p = r.json()
    assert p["exists"] is True
    assert p["preset"]["preset_id"] == "documentary_story"
    assert p["generation_context"]["preset"] == {"id": "documentary_story", "version": 1}
    assert p["generation_context"]["input_source"] == "perm.md"
    assert p["checkpoint"]["stages"] == {"normalize": "done", "plan_axes": "done",
                                         "compile_storyboard": "done"}
    assert len(p["review"]) >= 1 and p["review"][0]["nodes"][0]["hook"]
    assert p["scene_plan"]["chapters"][0]["theme"] == "dark-tech"  # documentary → theme
    assert any(f["rule"] == "hook_opening" for f in p["consistency"])  # question 钩子 vs story_first


def test_create_requires_file(client):
    r = client.post("/api/script/workspace", data={"preset": "technical_explainer"})
    assert r.status_code == 400


def test_change_preset_regenerates(client):
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "documentary_story@1"})
    r = client.post("/api/script/workspace/preset", json={"preset_id": "casual_creator"})
    assert r.status_code == 200
    p = r.json()
    assert p["preset"]["preset_id"] == "casual_creator"
    assert p["generation_context"]["preset"]["id"] == "casual_creator"
    assert p["checkpoint"]["stages"]["plan_axes"] == "done"  # 已重跑
    assert p["scene_plan"]["chapters"][0]["theme"] == "apple-minimal"  # casual → theme


def test_change_preset_unknown_rejected(client):
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")})
    r = client.post("/api/script/workspace/preset", json={"preset_id": "xxx@9"})
    assert r.status_code == 400 and "未知预设" in r.json()["error"]


def test_resume_after_create(client):
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "technical_explainer"})
    r = client.post("/api/script/workspace/resume")
    assert r.status_code == 200
    assert r.json()["checkpoint"]["stages"]["plan_axes"] == "done"
