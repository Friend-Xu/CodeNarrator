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


# ── C-076 Phase 6：GitHub Repo URL 导入（网络获取全部打桩——测试不发请求）──

def test_create_with_repo_url(client, monkeypatch):
    """GitHub URL → README 素材 → 全链。"""
    monkeypatch.setattr(
        "src.ui.script_api._fetch_repo_readme",
        lambda url: ("whisperx_README.md",
                     "# WhisperX\n\n语音识别工具。".encode("utf-8")))
    r = client.post("/api/script/workspace",
                    data={"preset": "documentary_story@1",
                          "repo_url": "https://github.com/m-bain/whisperX"})
    assert r.status_code == 200
    p = r.json()
    assert p["exists"] is True
    assert p["generation_context"]["input_source"] == "whisperx_README.md"
    assert p["checkpoint"]["stages"]["compile_storyboard"] == "done"


def test_create_with_repo_url_only(client, monkeypatch):
    """repo_url 与 file 二选一：只有 URL 也成立。"""
    monkeypatch.setattr(
        "src.ui.script_api._fetch_repo_readme",
        lambda url: ("README.md", "# X\n\n内容。".encode("utf-8")))
    r = client.post("/api/script/workspace",
                    data={"repo_url": "https://github.com/a/b"})
    assert r.status_code == 200
    assert r.json()["exists"] is True


def test_repo_url_invalid_format_rejected(client):
    """非 GitHub 仓库 URL → 400（不伪造素材）。"""
    r = client.post("/api/script/workspace",
                    data={"repo_url": "https://example.com/not-github"})
    assert r.status_code == 400
    assert "GitHub" in r.json()["error"]


def test_repo_url_fetch_failure_rejected(client, monkeypatch):
    """fetch 失败 → 400（不伪造素材）。"""
    def _fail(url):
        raise ValueError("网络不可达")
    monkeypatch.setattr("src.ui.script_api._fetch_repo_readme", _fail)
    r = client.post("/api/script/workspace",
                    data={"repo_url": "https://github.com/a/b"})
    assert r.status_code == 400
    assert "error" in r.json()


# ── C-076 Phase 7 铺平：Scene Handoff 桥接 + 媒体生产链执行 ───────

def test_scene_handoff_propose_accept(client):
    """scene_plan → Proposal → Accept → scene 资产注册（C-042）。"""
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "documentary_story@1"})
    r = client.post("/api/script/scenes/propose")
    assert r.status_code == 200
    handoff = r.json()["scene_handoff"]
    assert len(handoff["created"]) >= 1
    step_id = handoff["created"][0]
    acc = client.post(f"/api/script/scenes/cr_scene_{step_id}/accept")
    assert acc.status_code == 200
    a = acc.json()["scene_accept"]
    assert a["artifact_id"] == f"scene_{step_id}"
    # 幂等：已确认 step 再 propose → skipped
    r2 = client.post("/api/script/scenes/propose")
    assert step_id in r2.json()["scene_handoff"]["skipped"]


def test_production_generate_chain(client):
    """创建 → propose → accept → Run Production Chain：audio→timeline→render。"""
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "documentary_story@1"})
    handoff = client.post("/api/script/scenes/propose").json()["scene_handoff"]
    for step_id in handoff["created"]:
        assert client.post(f"/api/script/scenes/cr_scene_{step_id}/accept").status_code == 200
    r = client.post("/api/script/production/generate")
    assert r.status_code == 200
    p = r.json()
    assert p["exists"] is True
    assert p["chain_result"]["executed"] == \
        ["audio", "timeline", "render_execution"]
    # 链上产物已注册
    assert p["production"]["audio"]["done"] is True
    assert p["production"]["timeline"]["done"] is True
    assert p["production"]["render"]["done"] is True


# ── M4-06B（C-047）：Final Artifact GUI Projection ────────────────────

def _build_production_chain(client, tmp_path):
    """create → scenes accept → audio → timeline → render（确定性，无 LLM）。"""
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "technical_explainer"})
    from pathlib import Path
    ws = Path(tmp_path / "script_ws")
    from src.core.artifacts import ArtifactStore
    from src.models.creative_preset import CreativePreset
    from src.modules.audio_runtime import MockProvider, run_audio
    from src.modules.render_execution import MockRenderer, run_render_execution
    from src.modules.timeline_assembly import assemble_timeline
    from src.services.proposal import ProposalService
    from src.services.scene_handoff import propose_scene_from_plan
    from src.services.scene_plan import apply_scene
    from src.utils.file_io import read_json
    preset = CreativePreset.model_validate(
        read_json(str(ws / "config" / "preset.json")))
    store = ArtifactStore(str(ws))
    plan = read_json(str(ws / "scenes" / "scene_plan.json"))
    for ch in plan["chapters"]:
        for s in ch["steps"]:
            r = propose_scene_from_plan(store, s["step_id"], preset=preset)
            svc = ProposalService(str(store.root))
            svc.create({"proposal_id": r["proposal_id"], "type": "creation",
                        "target": {"artifact_id": "scene", "step_id": s["step_id"]},
                        "change_summary": "handoff", "impact_set": [],
                        "payload": r["payload"],
                        "decision_origin": "system_default"})
            apply_scene(store, r["payload"]["scene"], r["proposal_id"])
            svc.transition(r["proposal_id"], "accepted")
    run_audio(str(ws), provider=MockProvider(), preset=preset)
    assemble_timeline(str(ws))
    run_render_execution(str(ws), provider=MockRenderer())
    return ws, store


def test_production_chain_projection_states(client, tmp_path):
    """生产链投影：audio/timeline/render 存在性 + final 缺失（只读派生）。"""
    _build_production_chain(client, tmp_path)
    p = client.get("/api/script/workspace").json()
    prod = p["production"]
    assert prod["audio"]["done"] is True and prod["audio"]["version"] == 1
    assert prod["timeline"]["done"] is True and prod["timeline"]["stale"] is False
    assert prod["render"]["done"] is True
    assert prod["final"]["done"] is False and prod["final"]["content"] is None


def test_compose_gui_execution_only(client, tmp_path):
    """验收 A + C 前半：compose 只改变 final_artifact，上游版本全不变；
    事件为执行类（CompositionStarted/Completed），无 ProposalCreated。"""
    ws, store = _build_production_chain(client, tmp_path)
    before = {aid: store.current_version(aid)
              for aid in ("scene_ch_01_s01", "audio_manifest", "timeline",
                          "render_execution")}
    r = client.post("/api/script/compose")
    assert r.status_code == 200
    prod = r.json()["production"]
    assert prod["final"]["done"] is True
    assert prod["final"]["content"]["duration"] > 0
    assert prod["final"]["content"]["timeline_ref"] == {"artifact": "timeline",
                                                        "version": 1}
    for aid, v in before.items():
        assert store.current_version(aid) == v, aid  # 上游版本不变
    assert (ws / "renders" / "final" / "video.mock").exists()
    types = [e["type"] for e in server._events]
    assert "CompositionStarted" in types and "CompositionCompleted" in types
    assert "ProposalCreated" not in types  # 执行非决策（验收 C）


def test_compose_projection_direct_metadata(client, tmp_path):
    """验收 B：投影直读 final_artifact 元数据——timeline 内容变化后
    duration 不重新计算（来自 artifact 快照，GUI 不拼事实）。"""
    from src.core.artifacts import ArtifactStore
    from src.models.creative_preset import CreativePreset
    from src.modules.audio_runtime import MockProvider, run_audio
    from src.modules.timeline_assembly import assemble_timeline
    from src.utils.file_io import read_json
    ws, store = _build_production_chain(client, tmp_path)
    client.post("/api/script/compose")
    p1 = client.get("/api/script/workspace").json()
    d1 = p1["production"]["final"]["content"]["duration"]
    # 投影内容 == artifact 快照（直读，非重算）
    assert p1["production"]["final"]["content"] == store.read("final_artifact")["content"]
    # 改 timeline 内容（脚本变长 → audio 重生成 → timeline v2）
    script = read_json(str(ws / "planning" / "script.json"))
    script["sections"][0]["narration"][0]["text"] = "六种模式控制访问范围非常明确。"
    from pathlib import Path
    (ws / "planning" / "script.json").write_text(
        json.dumps(script, ensure_ascii=False), encoding="utf-8")
    for ch in ("ch_01", "ch_02"):
        (ws / "audio" / "artifacts" / f"chapter_{ch}.mp3").unlink(missing_ok=True)
    preset = CreativePreset.model_validate(
        read_json(str(ws / "config" / "preset.json")))
    run_audio(str(ws), provider=MockProvider(), preset=preset)
    assemble_timeline(str(ws))
    assert store.current_version("timeline") == 2
    assert store.is_stale("final_artifact") is True
    p2 = client.get("/api/script/workspace").json()
    assert p2["production"]["final"]["content"]["duration"] == d1  # 不重算
    assert p2["production"]["timeline"]["stale"] is False  # timeline 自身已刷新
    assert p2["production"]["final"]["stale"] is True  # final 需重做


def test_compose_rejects_missing_render(client, tmp_path):
    """compose gate：有 timeline 但无 render_execution → 400 + ErrorOccurred。"""
    from pathlib import Path
    ws = Path(tmp_path / "script_ws")
    from src.core.artifacts import ArtifactStore
    from src.models.creative_preset import CreativePreset
    from src.modules.audio_runtime import MockProvider, run_audio
    from src.modules.timeline_assembly import assemble_timeline
    from src.services.proposal import ProposalService
    from src.services.scene_handoff import propose_scene_from_plan
    from src.services.scene_plan import apply_scene
    from src.utils.file_io import read_json
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")})
    preset = CreativePreset.model_validate(
        read_json(str(ws / "config" / "preset.json")))
    store = ArtifactStore(str(ws))
    plan = read_json(str(ws / "scenes" / "scene_plan.json"))
    for ch in plan["chapters"]:
        for s in ch["steps"]:
            r = propose_scene_from_plan(store, s["step_id"], preset=preset)
            svc = ProposalService(str(store.root))
            svc.create({"proposal_id": r["proposal_id"], "type": "creation",
                        "target": {"artifact_id": "scene", "step_id": s["step_id"]},
                        "change_summary": "h", "impact_set": [],
                        "payload": r["payload"],
                        "decision_origin": "system_default"})
            apply_scene(store, r["payload"]["scene"], r["proposal_id"])
            svc.transition(r["proposal_id"], "accepted")
    run_audio(str(ws), provider=MockProvider(), preset=preset)
    assemble_timeline(str(ws))
    r = client.post("/api/script/compose")
    assert r.status_code == 400 and "render_execution" in r.json()["error"]
    assert any(e["type"] == "ErrorOccurred" for e in server._events)


def test_open_folder(client, tmp_path, monkeypatch):
    """Open Folder：本地桌面动作（Windows os.startfile）。"""
    _build_production_chain(client, tmp_path)
    client.post("/api/script/compose")
    called = []
    monkeypatch.setattr("os.startfile", lambda p: called.append(p))
    r = client.post("/api/script/open-folder")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert called and called[0].endswith("renders" + "\\final") or "renders" in called[0]


def test_media_serves_final_output(client, tmp_path):
    """/api/media 扩展 renders/final（C-047 ⑤）；路径穿越仍拦截。"""
    _build_production_chain(client, tmp_path)
    client.post("/api/script/compose")
    r = client.get("/api/media/renders/final/video.mock")
    assert r.status_code == 200 and len(r.content) > 0
    r2 = client.get("/api/media/../planning/script.json")
    assert r2.status_code == 404


# ── C-079 Phase 1-B：Progress Summary 投影字段（只读派生）────────

def test_progress_scenes_confirmed_projection(client, tmp_path):
    """scenes 只读字段：total=scene_plan steps 数；accept 后 confirmed 跟随。"""
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "technical_explainer"})
    p0 = client.get("/api/script/workspace").json()
    assert p0["scenes"]["confirmed"] == 0
    total = p0["scenes"]["total"]
    assert total > 0
    handoff = client.post("/api/script/scenes/propose").json()["scene_handoff"]
    assert len(handoff["created"]) == total
    for step_id in handoff["created"]:
        assert client.post(f"/api/script/scenes/cr_scene_{step_id}/accept").status_code == 200
    p1 = client.get("/api/script/workspace").json()
    assert p1["scenes"] == {"confirmed": total, "total": total}


def test_progress_projection_readonly(client, tmp_path):
    """A1：Progress 投影只读——调用 /api/script/workspace 前后 artifact 版本全等。"""
    _build_production_chain(client, tmp_path)
    from src.core.artifacts import ArtifactStore
    store = ArtifactStore(str(tmp_path / "script_ws"))
    before = {a: store.current_version(a) for a in store.all_artifacts()}
    client.get("/api/script/workspace")
    client.get("/api/script/workspace")
    after = {a: store.current_version(a) for a in store.all_artifacts()}
    assert after == before


def test_progress_production_version_after_timeline_change(client, tmp_path):
    """A3：timeline v1 → v2 后投影版本跟随（render 未重跑时版本语义）。"""
    from src.utils.file_io import read_json
    ws, _ = _build_production_chain(client, tmp_path)
    script = read_json(str(ws / "planning" / "script.json"))
    script["sections"][0]["narration"][0]["text"] = "六种模式控制访问范围非常明确。"
    (ws / "planning" / "script.json").write_text(
        json.dumps(script, ensure_ascii=False), encoding="utf-8")
    for ch in ("ch_01", "ch_02"):
        (ws / "audio" / "artifacts" / f"chapter_{ch}.mp3").unlink(missing_ok=True)
    from src.models.creative_preset import CreativePreset
    from src.modules.audio_runtime import MockProvider, run_audio
    from src.modules.timeline_assembly import assemble_timeline
    preset = CreativePreset.model_validate(read_json(str(ws / "config" / "preset.json")))
    run_audio(str(ws), provider=MockProvider(), preset=preset)
    assemble_timeline(str(ws))
    p = client.get("/api/script/workspace").json()["production"]
    assert p["timeline"]["version"] == 2
    assert p["render"]["version"] == 1 and p["render"]["stale"] is True


# ── C-081 Phase 1-C：Scene Card / Subtitle / Audio 投影（只读）──────

def test_scene_plan_scene_summary_projection(client, tmp_path):
    """C1：scene_plan steps 附 scene 资产摘要（confirmed/type/purpose）；未确认=None。"""
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "technical_explainer"})
    plan0 = client.get("/api/script/workspace").json()["scene_plan"]
    step_ids = [s["step_id"] for ch in plan0["chapters"] for s in ch["steps"]]
    assert all(s["scene"] is None for ch in plan0["chapters"] for s in ch["steps"])
    handoff = client.post("/api/script/scenes/propose").json()["scene_handoff"]
    for step_id in handoff["created"]:
        assert client.post(f"/api/script/scenes/cr_scene_{step_id}/accept").status_code == 200
    plan1 = client.get("/api/script/workspace").json()["scene_plan"]
    for ch in plan1["chapters"]:
        for s in ch["steps"]:
            assert s["scene"] is not None and s["scene"]["confirmed"] is True
            assert s["scene"]["type"] in ("statement", "flow")
            assert s["scene"]["purpose"]


def test_audio_stage_chapters_projection(client, tmp_path):
    """C3：audio stage 附 chapters（audio_artifact/duration 只读透传）。"""
    _build_production_chain(client, tmp_path)
    audio = client.get("/api/script/workspace").json()["production"]["audio"]
    assert audio["done"] is True
    assert len(audio["chapters"]) >= 1
    assert audio["chapters"][0]["audio_artifact"].startswith("audio/")
    assert audio["chapters"][0]["duration"] > 0


def test_media_serves_script_audio(client, tmp_path):
    """C3：media 端点服务剧本工作区 audio/（试听文件服务）。"""
    _build_production_chain(client, tmp_path)
    r = client.get("/api/media/audio/artifacts/chapter_ch_01.mp3")
    assert r.status_code == 200 and len(r.content) > 0


# ── C-083 Modification Loop：意图 → Proposal → Approval → 应用 ──

class FakeLLM:
    """打桩 LLM：候选 = 原文 + 后缀（确定性改写，无网络）。"""

    def chat(self, *, messages, system, max_tokens):
        current = messages[0]["content"]
        for line in current.splitlines():
            if line.startswith("原旁白："):
                return line[len("原旁白："):] + "（讲得更浅）"
        return "改写失败"


def test_modification_propose_targets_narrative_unit(client, tmp_path, monkeypatch):
    """M1/M2：修改意图 → Modification Proposal（target/change_intent/impact）。"""
    monkeypatch.setattr("src.llm.factory.create_planning_provider",
                        lambda: FakeLLM())
    monkeypatch.setattr("src.ui.script_api._llm_available", lambda: True)
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "technical_explainer"})
    r = client.post("/api/script/modification/propose",
                    json={"intent": "把 Agent 部分讲浅一点"})
    assert r.status_code == 200
    p = r.json()["proposal"]
    assert p["target"]["level"] == "narrative_unit"
    assert "n_" in p["target"]["ref"]
    assert p["change_intent"] == "把 Agent 部分讲浅一点"
    assert p["operation"] == "simplify_narrative"
    # M2：Expected Impact 三要素
    assert p["expected_impact"]["scenes"]
    assert p["expected_impact"]["voice_regeneration"] is True
    assert "audio_manifest" in p["expected_impact"]["artifacts_stale"]


def test_modification_propose_unresolved_returns_candidates(client, tmp_path):
    """目标无法定位 → unresolved + 候选目标列表（不伪造 target）。"""
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "technical_explainer"})
    r = client.post("/api/script/modification/propose",
                    json={"intent": "把不存在的主题讲浅一点"})
    assert r.status_code == 200
    j = r.json()
    assert j["ok"] is False and j["unresolved"] is True
    assert "proposal" not in j  # 无目标不产 Proposal


def test_pending_modifications_projection(client, tmp_path, monkeypatch):
    """A-041（Step 0）：pending_modifications 投影契约——
    propose 后出现 attention item（字段形状冻结），approve 后消失；
    Projection ≠ Domain Object（不含 full proposal 内容）。"""
    monkeypatch.setattr("src.llm.factory.create_planning_provider",
                        lambda: FakeLLM())
    monkeypatch.setattr("src.ui.script_api._llm_available", lambda: True)
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "technical_explainer"})

    ws0 = client.get("/api/script/workspace").json()
    assert ws0["pending_modifications"] == []  # 无提案 → 空列表

    r = client.post("/api/script/modification/propose",
                    json={"intent": "把 Agent 部分讲浅一点"})
    assert r.status_code == 200
    pid = r.json()["proposal"]["proposal_id"]

    ws1 = client.get("/api/script/workspace").json()
    items = ws1["pending_modifications"]
    assert len(items) == 1
    item = items[0]
    # 字段形状冻结（GUI-Refactor-Plan §4）
    assert item == {
        "id": pid,
        "type": "mutation_proposal",
        "source": "user",
        "status": "pending",
        "target": {"artifact": "script", "timeline_version": ""},
        "summary": "把 Agent 部分讲浅一点",
    }
    # Projection ≠ Domain Object：attention item 不含 candidate/impact 明细
    assert "candidate" not in item and "expected_impact" not in item

    acc = client.post(f"/api/script/modification/{pid}/approve")
    assert acc.status_code == 200
    ws2 = client.get("/api/script/workspace").json()
    assert ws2["pending_modifications"] == []  # approve 后消失（响应即投影一致）


def test_pending_modifications_with_timeline_version(client, tmp_path, monkeypatch):
    """有 timeline 资产时 target.timeline_version 派生为 vN（受影响版本锚点）。"""
    monkeypatch.setattr("src.llm.factory.create_planning_provider",
                        lambda: FakeLLM())
    monkeypatch.setattr("src.ui.script_api._llm_available", lambda: True)
    from src.core.artifacts import ArtifactStore
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "technical_explainer"})
    # 手工落 timeline 资产（v2），验证版本派生
    store = ArtifactStore(str(tmp_path / "script_ws"))
    store.write("timeline", {"tracks": []})   # v1
    store.write("timeline", {"tracks": []})   # v2

    client.post("/api/script/modification/propose",
                json={"intent": "把 Agent 部分讲浅一点"})
    ws = client.get("/api/script/workspace").json()
    item = ws["pending_modifications"][0]
    assert item["target"]["timeline_version"] == "v2"


def test_modification_get_full_proposal(client, tmp_path, monkeypatch):
    """A-041（Step 6）：GET full proposal 按需加载（Projection ≠ Domain Object）。"""
    monkeypatch.setattr("src.llm.factory.create_planning_provider",
                        lambda: FakeLLM())
    monkeypatch.setattr("src.ui.script_api._llm_available", lambda: True)
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "technical_explainer"})
    r = client.post("/api/script/modification/propose",
                    json={"intent": "把 Agent 部分讲浅一点"})
    pid = r.json()["proposal"]["proposal_id"]

    g = client.get(f"/api/script/modification/{pid}")
    assert g.status_code == 200
    p = g.json()["proposal"]
    assert p["proposal_id"] == pid
    assert p["change_intent"] == "把 Agent 部分讲浅一点"  # full proposal 含明细
    assert "candidate" in p and "expected_impact" in p


def test_modification_reject_transitions(client, tmp_path, monkeypatch):
    """A-041（Step 6）：reject → transition rejected，不产生事实变更；投影消失。"""
    monkeypatch.setattr("src.llm.factory.create_planning_provider",
                        lambda: FakeLLM())
    monkeypatch.setattr("src.ui.script_api._llm_available", lambda: True)
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "technical_explainer"})
    r = client.post("/api/script/modification/propose",
                    json={"intent": "把 Agent 部分讲浅一点"})
    pid = r.json()["proposal"]["proposal_id"]

    rej = client.post(f"/api/script/modification/{pid}/reject")
    assert rej.status_code == 200
    assert rej.json()["modification_reject"] == pid
    ws = client.get("/api/script/workspace").json()
    assert ws["pending_modifications"] == []  # 拒绝后从 attention 消失
    # 未知提案 → 400
    assert client.post("/api/script/modification/nonexist/reject").status_code == 400


def test_modification_approve_applies_and_bumps_version(client, tmp_path, monkeypatch):
    """M3/M4/M6：Approval 后候选落盘 → script v2（v1 快照 immutable），内容变化。"""
    monkeypatch.setattr("src.llm.factory.create_planning_provider",
                        lambda: FakeLLM())
    monkeypatch.setattr("src.ui.script_api._llm_available", lambda: True)
    from src.utils.file_io import read_json
    ws = Path(tmp_path / "script_ws")
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "technical_explainer"})
    text1 = read_json(str(ws / "planning" / "script.json")) \
        ["sections"][0]["narration"][0]["text"]
    r = client.post("/api/script/modification/propose",
                    json={"intent": "把 Agent 部分讲浅一点"})
    pid = r.json()["proposal"]["proposal_id"]
    acc = client.post(f"/api/script/modification/{pid}/approve")
    assert acc.status_code == 200
    a = acc.json()["modification_accept"]
    assert a["status"] == "accepted" and a["regenerate"] is True
    assert a["version"] == 2  # M4：新版本
    # M6：v1 快照 immutable（planning/script.versions/），根文件 = 候选
    v1_snap = read_json(str(ws / "planning" / "script.versions" / "v1.json"))
    assert v1_snap["sections"][0]["narration"][0]["text"] == text1
    v2_text = read_json(str(ws / "planning" / "script.json")) \
        ["sections"][0]["narration"][0]["text"]
    assert v2_text != text1  # 候选已应用
    assert v2_text.endswith("（讲得更浅）")
    assert read_json(str(ws / "runtime" / "script_version.json"))["version"] == 2
    # 批准后 audio checkpoint 清空——重跑链必须重生成音频（新旁白配新音频）
    cp = read_json(str(ws / "runtime" / "checkpoint.json"))
    assert "audio_generate" not in cp["stages"]


def test_modification_approve_requires_type(client, tmp_path):
    """非 modification 提案 → 400（领域 handler 类型守卫）。"""
    client.post("/api/script/workspace",
                files={"file": ("perm.md", "# 权限模式\n\n六种模式。", "text/markdown")},
                data={"preset": "technical_explainer"})
    r = client.post("/api/script/modification/xxx/approve")
    assert r.status_code == 400


# ── C-085 Production Status Truthfulness：audio 完整性投影 ──────

class TestC085AudioTruth:
    """status 枚举冻结 missing/partial/done——状态来自真实 artifact
    completeness（manifest chapters + checkpoint failed），非 checkpoint
    粗粒度；投影只读（A3：不写 runtime）。"""

    def _audio(self, client) -> dict:
        return client.get("/api/script/workspace").json()["production"]["audio"]

    def test_full_chain_status_done(self, client, tmp_path):
        _build_production_chain(client, tmp_path)
        a = self._audio(client)
        assert a["status"] == "done"
        assert a["expected_chapters"] == a["completed_chapters"] >= 1
        assert a["failed_chapters"] == []

    def test_partial_with_failed_chapter(self, client, tmp_path):
        ws = Path(tmp_path / "script_ws")
        (ws / "scenes").mkdir(parents=True)
        (ws / "runtime").mkdir()
        from src.core.artifacts import ArtifactStore
        from src.utils.file_io import write_json
        write_json(str(ws / "scenes" / "scene_plan.json"),
                   {"chapters": [{"id": "ch_01", "steps": []},
                                 {"id": "ch_02", "steps": []}]})
        ArtifactStore(str(ws)).write("audio_manifest", {
            "chapters": [{"chapter_id": "ch_01",
                          "audio_artifact": "audio/artifacts/ch_01.mp3",
                          "duration": 1.0}]})
        write_json(str(ws / "runtime" / "checkpoint.json"),
                   {"stages": {"audio_generate": {"ch_01": "done",
                                                  "ch_02": "failed"}}})
        a = self._audio(client)
        assert a["status"] == "partial"          # A1：9/10 不能显示 Done
        assert a["expected_chapters"] == 2
        assert a["completed_chapters"] == 1
        assert a["failed_chapters"] == ["ch_02"]

    def test_missing_no_audio(self, client, tmp_path):
        client.post("/api/script/workspace",
                    files={"file": ("perm.md", "# 权限模式\n\n六种模式。",
                                    "text/markdown")},
                    data={"preset": "technical_explainer"})
        a = self._audio(client)
        assert a["status"] == "missing"
        assert a["completed_chapters"] == 0
        assert a["expected_chapters"] >= 1

    def test_projection_does_not_modify_runtime(self, client, tmp_path):
        import hashlib
        _build_production_chain(client, tmp_path)
        ws = Path(tmp_path / "script_ws")
        files = sorted(ws.glob("*.json")) + [ws / "runtime" / "checkpoint.json"]
        before = {str(f.relative_to(ws)): hashlib.sha256(f.read_bytes()).hexdigest()
                  for f in files}
        self._audio(client)  # 多次投影
        self._audio(client)
        after = {str(f.relative_to(ws)): hashlib.sha256(f.read_bytes()).hexdigest()
                 for f in files}
        assert before == after


# ── C-086-B Import Observability：Import Job 阶段投影 ───────────

class TestC086BImportJob:
    """阶段状态来自真实执行状态（checkpoint stages 派生）——前端不得
    模拟进度（§7 状态真实性）；映射 normalize→extracting / plan_axes→
    planning / compile_storyboard→building。"""

    def _job(self, client) -> dict:
        return client.get("/api/script/workspace").json()["import_job"]

    def test_no_checkpoint_pending(self, client):
        j = self._job(client)
        assert j["status"] == "pending"
        assert j["stage_index"] == 0 and j["stage_total"] == 3

    def test_mid_pipeline_stage_truthful(self, client, tmp_path):
        # 构造真实中间状态：normalize done、plan_axes 未完成
        ws = Path(tmp_path / "script_ws")
        (ws / "runtime").mkdir(parents=True)
        (ws / "planning").mkdir()
        from src.utils.file_io import write_json
        write_json(str(ws / "runtime" / "checkpoint.json"),
                   {"stages": {"normalize": "done"}})
        j = self._job(client)
        assert j["status"] == "planning"
        assert j["stage_index"] == 2
        assert j["stage_label"] == "分析章节关系"

    def test_completed(self, client, tmp_path):
        client.post("/api/script/workspace",
                    files={"file": ("perm.md", "# 权限模式\n\n六种模式。",
                                    "text/markdown")},
                    data={"preset": "technical_explainer"})
        j = self._job(client)
        assert j["status"] == "completed"
        assert j["stage_index"] == 3
        assert j["stage_label"] == "完成"


# ── P1 #3（Post-Beta Polish）：Accept 一致性——响应即投影，reload state identical ──

class TestP13AcceptConsistency:
    """Accept/Approve 响应 = 完整最新投影；GUI 无需再等轮询；重复操作被拒。

    验证：Accept → reload → state identical（P1 #3 验收）。
    """

    def _create(self, client):
        client.post("/api/script/workspace",
                    files={"file": ("perm.md", "# 权限模式\n\n六种模式。",
                                    "text/markdown")},
                    data={"preset": "documentary_story@1"})

    def test_scene_proposals_projected_until_accepted(self, client):
        """propose 响应投影列出待确认；accept 响应投影不再含该提案。"""
        self._create(client)
        r = client.post("/api/script/scenes/propose")
        handoff = r.json()["scene_handoff"]
        assert len(handoff["created"]) >= 1
        pend = r.json()["pending_scene_proposals"]
        assert {p["step_id"] for p in pend} == set(handoff["created"])
        step_id = handoff["created"][0]
        acc = client.post(f"/api/script/scenes/cr_scene_{step_id}/accept")
        assert acc.status_code == 200
        pend2 = acc.json()["pending_scene_proposals"]
        assert step_id not in {p["step_id"] for p in pend2}

    def test_accept_response_matches_reload(self, client):
        """Accept 响应投影与随后 GET workspace 一致（reload state identical）。"""
        self._create(client)
        handoff = client.post("/api/script/scenes/propose").json()["scene_handoff"]
        step_id = handoff["created"][0]
        acc = client.post(f"/api/script/scenes/cr_scene_{step_id}/accept").json()
        ws = client.get("/api/script/workspace").json()
        for key in ("pending_scene_proposals", "scenes", "production",
                    "corrections", "timeline"):
            assert acc[key] == ws[key]
        # 场景卡已确认（真实状态派生，非前端本地标记）
        confirmed = [s["step_id"] for ch in ws["scene_plan"]["chapters"]
                     for s in ch["steps"] if s.get("scene", {}).get("confirmed")]
        assert step_id in confirmed

    def test_duplicate_accept_rejected(self, client):
        """重复 accept → 400（列表已随投影消失；后端仍防御重复决策）。"""
        self._create(client)
        handoff = client.post("/api/script/scenes/propose").json()["scene_handoff"]
        step_id = handoff["created"][0]
        assert client.post(
            f"/api/script/scenes/cr_scene_{step_id}/accept").status_code == 200
        assert client.post(
            f"/api/script/scenes/cr_scene_{step_id}/accept").status_code == 400

    def test_modification_approve_response_is_full_projection(self, client,
                                                              tmp_path,
                                                              monkeypatch):
        """approve 响应 = 完整投影（GUI setProj(j) 即一致，无需再 load）。"""
        monkeypatch.setattr("src.llm.factory.create_planning_provider",
                            lambda: FakeLLM())
        monkeypatch.setattr("src.ui.script_api._llm_available", lambda: True)
        _build_production_chain(client, tmp_path)
        r = client.post("/api/script/modification/propose",
                        json={"intent": "把 Agent 部分讲浅一点"})
        pid = r.json()["proposal"]["proposal_id"]
        acc = client.post(f"/api/script/modification/{pid}/approve")
        assert acc.status_code == 200
        j = acc.json()
        assert j["modification_accept"]["version"] == 2  # script v2 已应用
        assert j["exists"] is True                       # 响应即完整投影
        ws = client.get("/api/script/workspace").json()
        for key in ("pending_scene_proposals", "production", "timeline",
                    "scene_plan"):
            assert j[key] == ws[key]
