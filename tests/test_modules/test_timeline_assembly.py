"""Timeline Assembly 测试 — M4-04（A-016/C-044）。

验收锚点：确定性组装（无 LLM）/ 全局连续时间线 / text_ratio 分配
（estimated）/ subtitle = boundaries projection / stale 单跳
（scene v2、audio 重生成）/ reconcile 不虚增版本 / checkpoint。
"""

import json

import pytest

from src.core.artifacts import ArtifactStore
from src.modules.audio_runtime import MockProvider, run_audio
from src.modules.preset_registry import PresetRegistry
from src.modules.timeline_assembly import assemble_timeline
from src.services.scene_handoff import propose_scene_from_plan
from src.services.scene_plan import apply_scene
from src.services.proposal import ProposalService


def _preset():
    return PresetRegistry().get("technical_explainer")


def _script(ch01_texts=("第一句内容。", "第二句内容。")):
    return {"script_id": "权限模式", "sections": [
        {"section_id": "ch_01", "title": "章节一",
         "narration": [{"id": f"n_00{i}", "text": t, "target_seconds": 5}
                       for i, t in enumerate(ch01_texts, start=1)]},
        {"section_id": "ch_02", "title": "章节二",
         "narration": [{"id": "n_003", "text": "第三句内容。",
                        "target_seconds": 5}]}]}


def _plan():
    return {"scene_plan_id": "权限模式", "chapters": [
        {"chapter_id": "ch_01", "theme": "gentleman", "steps": [
            {"step_id": "ch_01_s01", "type": "text", "title": "第一步",
             "narration_ref": "n_001"},
            {"step_id": "ch_01_s02", "type": "text", "title": "第二步",
             "narration_ref": "n_002"}]},
        {"chapter_id": "ch_02", "theme": "gentleman", "steps": [
            {"step_id": "ch_02_s01", "type": "text", "title": "第三步",
             "narration_ref": "n_003"}]}]}


def _scaffold(tmp_path, script=None, plan=None):
    script = script or _script()
    (tmp_path / "planning").mkdir(parents=True, exist_ok=True)
    (tmp_path / "planning" / "script.json").write_text(
        json.dumps(script, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "scenes").mkdir(parents=True, exist_ok=True)
    (tmp_path / "scenes" / "scene_plan.json").write_text(
        json.dumps(plan or _plan(), ensure_ascii=False), encoding="utf-8")
    (tmp_path / "config").mkdir(parents=True, exist_ok=True)
    (tmp_path / "config" / "preset.json").write_text(
        json.dumps(_preset().model_dump(), ensure_ascii=False), encoding="utf-8")
    (tmp_path / "runtime").mkdir(parents=True, exist_ok=True)
    (tmp_path / "runtime" / "checkpoint.json").write_text(
        json.dumps({"stages": {}}, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def _accept_scenes(ws):
    store = ArtifactStore(str(ws))
    plan = json.loads((ws / "scenes" / "scene_plan.json").read_text("utf-8"))
    for ch in plan["chapters"]:
        for s in ch["steps"]:
            r = propose_scene_from_plan(store, s["step_id"], preset=_preset())
            svc = ProposalService(str(store.root))
            svc.create({"proposal_id": r["proposal_id"], "type": "creation",
                        "target": {"artifact_id": "scene", "step_id": s["step_id"]},
                        "change_summary": "handoff", "impact_set": [],
                        "payload": r["payload"],
                        "decision_origin": "system_default"})
            apply_scene(store, r["payload"]["scene"], r["proposal_id"])
            svc.transition(r["proposal_id"], "accepted")
    return store


def _ws(tmp_path, **kw):
    """完整 workspace：script + scene_plan + confirmed scenes + audio。"""
    ws = _scaffold(tmp_path, **kw)
    _accept_scenes(ws)
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    return ws


def _read_timeline(ws):
    doc = ArtifactStore(str(ws)).read("timeline")
    assert doc is not None
    return doc["content"], doc


def _track(tl, name):
    return next(t for t in tl["tracks"] if t["type"] == name)


# ── 组装（确定性）──────────────────────────────────────────────────────

def test_assemble_full_tracks(tmp_path):
    """验收：三条 track + 全局连续时间线（chapter N 起始 = 前章累积）。"""
    ws = _ws(tmp_path)
    r = assemble_timeline(str(ws))
    assert r["ok"] and r["chapters"] == ["ch_01", "ch_02"]
    tl, _ = _read_timeline(ws)
    assert tl["timeline_version"] == "0.1"
    assert [t["type"] for t in tl["tracks"]] == ["scene", "audio", "subtitle"]

    scene = _track(tl, "scene")["items"]
    assert [(i["ref"], i["start"], i["end"]) for i in scene] == [
        ("scene_ch_01_s01", 0.0, 0.6),   # 6/12 × 1.2
        ("scene_ch_01_s02", 0.6, 1.2),
        ("scene_ch_02_s01", 1.2, 1.8)]   # ch_02 起始 = ch_01 时长累积

    audio = _track(tl, "audio")["items"]
    assert [(i["ref"], i["start"], i["end"]) for i in audio] == [
        ("audio/artifacts/chapter_ch_01.mp3", 0.0, 1.2),
        ("audio/artifacts/chapter_ch_02.mp3", 1.2, 1.8)]

    sub = _track(tl, "subtitle")["items"]
    assert [(i["ref"], i["text"], i["start"], i["end"]) for i in sub] == [
        ("script/ch_01/n_001", "第一句内容。", 0.0, 0.6),
        ("script/ch_01/n_002", "第二句内容。", 0.6, 1.2),
        ("script/ch_02/n_003", "第三句内容。", 1.2, 1.8)]


def test_assemble_text_ratio_uneven(tmp_path):
    """验收：text_ratio 按文本长度比例分配（6:8 字 → 0.6:0.8）。"""
    ws = _ws(tmp_path, script=_script(("第一句内容。", "第二句内容很长。")))
    assemble_timeline(str(ws))
    tl, _ = _read_timeline(ws)
    scene = _track(tl, "scene")["items"]
    assert [(i["start"], i["end"]) for i in scene[:2]] == [(0.0, 0.6), (0.6, 1.4)]


def test_assemble_metadata_estimated(tmp_path):
    """验收：scene allocation 是 composition decision（estimated，非真实时间）。"""
    ws = _ws(tmp_path)
    assemble_timeline(str(ws))
    tl, _ = _read_timeline(ws)
    assert tl["metadata"]["scene_allocation"] == {
        "method": "text_ratio", "status": "estimated"}


def test_assemble_registers_artifact_with_edges(tmp_path):
    """验收：timeline 注册 ArtifactStore（scene 版本 + audio_manifest 版本边）。"""
    ws = _ws(tmp_path)
    assemble_timeline(str(ws))
    _, doc = _read_timeline(ws)
    assert doc["version"] == 1
    assert doc["generated_from"] == [
        {"artifact": "scene_ch_01_s01", "version": 1},
        {"artifact": "scene_ch_01_s02", "version": 1},
        {"artifact": "scene_ch_02_s01", "version": 1},
        {"artifact": "audio_manifest", "version": 1}]
    assert ArtifactStore(str(ws)).is_stale("timeline") is False


def test_assemble_checkpoint_written(tmp_path):
    ws = _ws(tmp_path)
    assemble_timeline(str(ws))
    cp = json.loads((ws / "runtime" / "checkpoint.json").read_text("utf-8"))
    assert cp["stages"]["timeline_assembly"] == "done"


def test_assemble_rerun_no_version_inflation(tmp_path):
    """reconcile：内容不变重跑 → 不 bump 版本（防下游假 stale，C-044）。"""
    ws = _ws(tmp_path)
    assemble_timeline(str(ws))
    store = ArtifactStore(str(ws))
    assert store.current_version("timeline") == 1
    r = assemble_timeline(str(ws))
    assert r["status"] == "skipped"
    assert store.current_version("timeline") == 1
    assert store.is_stale("timeline") is False


# ── stale（C-036 单跳）────────────────────────────────────────────────

def test_assemble_stale_after_scene_revision(tmp_path):
    """验收 1：scene v1→v2 → timeline stale；重组装 → 边刷新，版本不 bump。"""
    from src.services.scene_revision import apply_scene_revision
    ws = _ws(tmp_path)
    assemble_timeline(str(ws))
    store = ArtifactStore(str(ws))
    v = apply_scene_revision(
        store, "ch_01_s01", "body",
        json.dumps([{"kind": "text", "content": "修订正文"}], ensure_ascii=False))
    assert v == 2
    assert store.is_stale("timeline") is True  # 单跳 stale

    r = assemble_timeline(str(ws))
    assert r["status"] == "edges_updated"  # 内容不变（分配来自 script 文本）
    assert store.current_version("timeline") == 1  # 不 bump
    assert store.is_stale("timeline") is False  # 边刷新到 v2


def test_assemble_stale_after_audio_regenerate(tmp_path):
    """验收 2：audio 重生成 → audio_manifest v2 → timeline stale；重组装闭合。"""
    ws = _ws(tmp_path)
    assemble_timeline(str(ws))
    store = ArtifactStore(str(ws))
    # 删除 ch_02 产物 → resume 重生成该章 → audio_manifest v2
    (ws / "audio" / "artifacts" / "chapter_ch_02.mp3").unlink()
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    assert store.current_version("audio_manifest") == 2
    assert store.is_stale("timeline") is True

    r = assemble_timeline(str(ws))
    assert r["status"] == "edges_updated"
    assert store.is_stale("timeline") is False


# ── 输入 gate ─────────────────────────────────────────────────────────

def test_assemble_gates_missing_audio_manifest(tmp_path):
    ws = _scaffold(tmp_path)
    _accept_scenes(ws)
    with pytest.raises(ValueError, match="缺失音频清单"):
        assemble_timeline(str(ws))


def test_assemble_gates_unconfirmed_scene(tmp_path):
    ws = _scaffold(tmp_path)
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    with pytest.raises(ValueError, match="ch_01_s01"):
        assemble_timeline(str(ws))


def test_assemble_gates_missing_boundaries(tmp_path):
    ws = _ws(tmp_path)
    for p in (ws / "audio" / "boundaries").glob("*.json"):
        p.unlink()
    with pytest.raises(ValueError, match="缺失 audio boundaries"):
        assemble_timeline(str(ws))


def test_assemble_gates_missing_scene_plan(tmp_path):
    _scaffold(tmp_path)
    (tmp_path / "scenes" / "scene_plan.json").unlink()
    with pytest.raises(RuntimeError, match="scene_plan"):
        assemble_timeline(str(tmp_path))


# ── workspace 集成 ─────────────────────────────────────────────────────

def test_workspace_run_timeline(monkeypatch, tmp_path):
    """workspace.run_timeline：create → audio → timeline 全链。"""
    from src.modules.script_pipeline import ScriptWorkspace
    split = json.dumps({"title": "t", "chapters": [{"id": "ch_01", "title": "c",
        "nodes": [{"id": "n_001", "chapter_id": "ch_01", "purpose": "p",
                   "narration_text": "x。", "duration_sec": 8}]}]},
        ensure_ascii=False)
    hook = json.dumps({"hooks": [{"node_id": "n_001", "hook": "h", "payoff": "p"}]},
                      ensure_ascii=False)
    shot = json.dumps({"shots": []}, ensure_ascii=False)

    class Rec:
        def __init__(self):
            self.prompts = []

        def chat(self, *, messages, system, max_tokens):
            self.prompts.append(messages[0]["content"])
            return [split, hook, shot].pop(0) if self.prompts else split

    monkeypatch.setattr("src.modules.axis_planner.planner.create_planning_provider",
                        lambda: Rec())
    src = tmp_path / "in.md"
    src.write_text("# 权限模式\n\n六种模式。", encoding="utf-8")
    ws = ScriptWorkspace(str(tmp_path))
    ws.create(str(src))
    ws.run_audio(provider=MockProvider())

    # confirmed scene 全 accept
    store = ArtifactStore(str(tmp_path))
    plan = json.loads((tmp_path / "scenes" / "scene_plan.json").read_text("utf-8"))
    for ch in plan["chapters"]:
        for s in ch["steps"]:
            r = propose_scene_from_plan(store, s["step_id"])
            svc = ProposalService(str(store.root))
            svc.create({"proposal_id": r["proposal_id"], "type": "creation",
                        "target": {"artifact_id": "scene", "step_id": s["step_id"]},
                        "change_summary": "handoff", "impact_set": [],
                        "payload": r["payload"],
                        "decision_origin": "system_default"})
            apply_scene(store, r["payload"]["scene"], r["proposal_id"])
            svc.transition(r["proposal_id"], "accepted")

    r = ws.run_timeline()
    assert r["ok"] and r["chapters"] == ["ch_01"]
    tl, doc = _read_timeline(tmp_path)
    assert doc["version"] == 1
    assert [t["type"] for t in tl["tracks"]] == ["scene", "audio", "subtitle"]
    assert len(_track(tl, "subtitle")["items"]) == 1
    assert ws.run_timeline()["status"] == "skipped"  # 重跑不 bump
    cp = json.loads((tmp_path / "runtime" / "checkpoint.json").read_text("utf-8"))
    assert cp["stages"]["timeline_assembly"] == "done"
