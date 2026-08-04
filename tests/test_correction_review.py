"""correction review API 测试 — M5-04 Timeline Correction Review（A-023/C-051）。

验收映射：
  A. preview 只计算不落盘——timeline 版本不变、无 patch 文件、无 proposal
  B. propose → patch 落盘 + correction proposal（human）；confirm →
     timeline vN+1 + render/final stale；reject → proposal rejected，
     timeline 不变
  C. 无 suggested_start/suggested_end（proposed_change 语义）；投影
     pending 项不含 patch_id（C-051 ⑥ Patch 不直接暴露给普通用户）
  D. timeline 只读投影含三轨道（GUI target 下拉 + 字幕文本）
"""

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agent import mcp_server as tools
from src.core.artifacts import ArtifactStore
from src.modules.audio_runtime import MockProvider, run_audio
from src.modules.render_execution import MockRenderer, run_render_execution
from src.modules.timeline_assembly import assemble_timeline
from src.services.proposal import ProposalService
from src.services.scene_handoff import propose_scene_from_plan
from src.services.scene_plan import apply_scene
from src.services.timeline_patch import list_patches
from src.ui import server
from src.utils.file_io import read_json


class RecordingProvider:
    def __init__(self, responses):
        self.responses = list(responses)

    def chat(self, *, messages, system, max_tokens):
        return self.responses.pop(0)


_SPLIT = json.dumps({
    "title": "测试", "chapters": [
        {"id": "ch_01", "title": "章节一", "nodes": [
            {"id": "n_001", "chapter_id": "ch_01", "purpose": "概述",
             "narration_text": "六种模式控制 Agent 访问。", "duration_sec": 8},
            {"id": "n_002", "chapter_id": "ch_01", "purpose": "细节",
             "narration_text": "权限边界决定行为范围。", "duration_sec": 8}]},
        {"id": "ch_02", "title": "章节二", "nodes": [
            {"id": "n_003", "chapter_id": "ch_02", "purpose": "总结",
             "narration_text": "工具可用性与权限分离。", "duration_sec": 8},
            {"id": "n_004", "chapter_id": "ch_02", "purpose": "收尾",
             "narration_text": "确认流程保障安全。", "duration_sec": 8}]}]},
    ensure_ascii=False)
_HOOK = json.dumps({"hooks": [{"node_id": "n_001", "hook": "你知道吗？",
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


def _build_chain(client, tmp_path) -> tuple[Path, ArtifactStore]:
    """create → scenes accept → audio → timeline → render → compose（确定性）。"""
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "technical_explainer"})
    ws = Path(tmp_path / "script_ws")
    store = ArtifactStore(str(ws))
    from src.models.creative_preset import CreativePreset
    preset = CreativePreset.model_validate(read_json(str(ws / "config" / "preset.json")))
    plan = read_json(str(ws / "scenes" / "scene_plan.json"))
    for ch in plan["chapters"]:
        for s in ch["steps"]:
            r = propose_scene_from_plan(store, s["step_id"], preset=preset)
            svc = ProposalService(str(store.root))
            svc.create({"proposal_id": r["proposal_id"], "type": "creation",
                        "target": {"artifact_id": "scene", "step_id": s["step_id"]},
                        "change_summary": "handoff", "impact_set": [],
                        "payload": r["payload"], "decision_origin": "system_default"})
            apply_scene(store, r["payload"]["scene"], r["proposal_id"])
            svc.transition(r["proposal_id"], "accepted")
    run_audio(str(ws), provider=MockProvider(), preset=preset)
    assemble_timeline(str(ws))
    run_render_execution(str(ws), provider=MockRenderer())
    client.post("/api/script/compose")
    return ws, store


def _track(timeline: dict, t: str) -> list[dict]:
    return next(track["items"] for track in timeline["tracks"] if track["type"] == t)


# ── 验收 A：preview 只计算不落盘 ─────────────────────────────────────

def test_preview_only_computes(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    tl = store.read("timeline")
    item = _track(tl["content"], "subtitle")[0]
    v_before = tl["version"]

    r = client.post("/api/script/correction/preview", json={
        "patch_type": "subtitle_shift",
        "target": {"track": "subtitle", "item_ref": item["ref"]},
        "delta_sec": 0.8})
    assert r.status_code == 200
    j = r.json()
    assert j["before"] == {"start": item["start"], "end": item["end"]}
    assert j["after"] == {"start": round(item["start"] + 0.8, 3),
                          "end": round(item["end"] + 0.8, 3)}
    assert j["base_version"] == 1
    # 未确认内容不能成为系统事实：无 patch 文件、无 proposal、版本不变
    assert list_patches(str(ws)) == []
    assert store.current_version("timeline") == v_before
    assert ProposalService(str(ws)).get_pending() == []


def test_preview_rejects_bad_input(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    r = client.post("/api/script/correction/preview", json={
        "patch_type": "subtitle_shift",
        "target": {"track": "subtitle", "item_ref": "nope"}, "delta_sec": 0.5})
    assert r.status_code == 400 and "未找到目标项" in r.json()["error"]
    item = _track(store.read("timeline")["content"], "scene")[0]
    r = client.post("/api/script/correction/preview", json={
        "patch_type": "scene_duration_adjustment",
        "target": {"track": "scene", "item_ref": item["ref"]}, "delta_sec": 0})
    assert r.status_code == 400 and "不能为 0" in r.json()["error"]


# ── 验收 B + C：propose → confirm（应用链）───────────────────────────

def test_propose_confirm_flow(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    item = _track(store.read("timeline")["content"], "subtitle")[0]

    r = client.post("/api/script/correction/propose", json={
        "patch_type": "subtitle_shift",
        "target": {"track": "subtitle", "item_ref": item["ref"]},
        "delta_sec": 0.8})
    assert r.status_code == 200
    p = r.json()
    assert len(p["corrections"]["pending"]) == 1
    pend = p["corrections"]["pending"][0]
    assert pend["patch_type"] == "subtitle_shift"
    assert pend["before"] == {"start": item["start"], "end": item["end"]}
    assert "suggested_start" not in pend and "suggested_end" not in pend  # C-051 ③
    assert "patch_id" not in pend  # C-051 ⑥：pending 投影不含 patch_id
    assert list_patches(str(ws)) == ["patch_001"]  # 技术视图：patch 落盘
    svc = ProposalService(str(ws))
    prop = svc.get(pend["proposal_id"])
    assert prop["type"] == "correction" and prop["decision_origin"] == "human"

    r2 = client.post("/api/script/correction/confirm",
                     json={"proposal_id": pend["proposal_id"]})
    assert r2.status_code == 200
    p2 = r2.json()
    assert p2["production"]["timeline"]["version"] == 2
    assert p2["production"]["render"]["stale"] is True   # 单跳 stale
    assert p2["production"]["final"]["stale"] is True
    assert p2["corrections"]["pending"] == []
    assert p2["corrections"]["applied"] == ["patch_001"]
    types = [e["type"] for e in server._events]
    assert "CorrectionProposed" in types and "CorrectionApplied" in types


# ── 验收 B 后半：reject 不产生变更 ──────────────────────────────────

def test_reject_flow(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    item = _track(store.read("timeline")["content"], "subtitle")[0]
    client.post("/api/script/correction/propose", json={
        "patch_type": "subtitle_shift",
        "target": {"track": "subtitle", "item_ref": item["ref"]},
        "delta_sec": 0.8})
    pend = client.get("/api/script/workspace").json()["corrections"]["pending"][0]
    v_before = store.current_version("timeline")

    r = client.post("/api/script/correction/reject",
                    json={"proposal_id": pend["proposal_id"]})
    assert r.status_code == 200
    p = r.json()
    assert p["corrections"]["pending"] == []
    assert p["corrections"]["applied"] == []
    assert store.current_version("timeline") == v_before  # 不产生变更
    svc = ProposalService(str(ws))
    assert svc.get(pend["proposal_id"])["status"] == "rejected"


# ── 验收 D：timeline 只读投影（GUI target 下拉）──────────────────────

def test_timeline_projection_for_targets(client, tmp_path):
    _build_chain(client, tmp_path)
    p = client.get("/api/script/workspace").json()
    tl = p["timeline"]
    assert tl["exists"] is True and tl["version"] == 1
    types = {t["type"] for t in tl["tracks"]}
    assert types == {"scene", "audio", "subtitle"}
    subtitle = next(t for t in tl["tracks"] if t["type"] == "subtitle")
    assert subtitle["items"] and all(i["text"] for i in subtitle["items"])
    scene = next(t for t in tl["tracks"] if t["type"] == "scene")
    assert scene["items"][0]["ref"].startswith("scene_")
