"""correction runtime 测试 — M5-03 Timeline Correction Runtime（A-022/C-050）。

验收映射：
  A. byte invariant——apply 后 script/scene/audio/audio_manifest/render
     文件 hash 不变；仅 timeline 变化（验收 A 唯一允许）
  B. 单跳 stale——timeline v2 → render/final stale；audio/scene/script
     不 stale（非时间事实消费者）
  C. 三 patch 行为——subtitle_shift 平移时长不变；scene 章内吸收
     （后序顺延，audio 章尾锚定）；audio_boundary_alignment 只动
     scene allocation（start 对齐，audio 窗口不变）
  D. duplicate 拒绝 + base version 拒绝 + before mismatch 拒绝
"""

import hashlib
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agent import mcp_server as tools
from src.core.artifacts import ArtifactStore
from src.models.timeline_patch import (PatchProvenance, PatchTarget,
                                       PatchWindow, TimelinePatch)
from src.modules.audio_runtime import MockProvider, run_audio
from src.modules.correction import accept_correction, apply_patch, propose_correction
from src.modules.render_execution import MockRenderer, run_render_execution
from src.modules.timeline_assembly import assemble_timeline
from src.services.proposal import ProposalService
from src.services.scene_handoff import propose_scene_from_plan
from src.services.scene_plan import apply_scene
from src.services.timeline_patch import load_patch, save_patch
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


# ── helpers ───────────────────────────────────────────────────────────

def _track(timeline: dict, t: str) -> list[dict]:
    return next(track["items"] for track in timeline["tracks"] if track["type"] == t)


def _patch(patch_type: str, track: str, item_ref: str, delta: float,
           before: tuple[float, float], version: int = 1) -> TimelinePatch:
    s, e = before
    if patch_type == "subtitle_shift":
        after = (s + delta, e + delta)
    elif patch_type == "scene_duration_adjustment":
        after = (s, e + delta)
    else:  # audio_boundary_alignment：start 对齐，end 不动
        after = (s + delta, e)
    return TimelinePatch(
        patch_type=patch_type,
        target=PatchTarget(track=track, item_ref=item_ref),
        delta_sec=delta,
        before=PatchWindow(start=s, end=e),
        after=PatchWindow(start=after[0], end=after[1]),
        created_from=PatchProvenance(source="correction_review", timeline_version=version))


def _chapter_end(timeline: dict, scene_item: dict) -> float:
    return next(a["end"] for a in _track(timeline, "audio")
                if scene_item["start"] >= a["start"] - 1e-6
                and scene_item["end"] <= a["end"] + 1e-6)


def _sha(paths: list[Path]) -> dict:
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in paths if p.exists()}


# ── 验收 A：byte invariant ───────────────────────────────────────────

def test_byte_invariant(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    immutable = [
        ws / "planning" / "script.json",
        ws / "audio_manifest.json",
        *sorted(ws.glob("scene_*.json")),
        *sorted(ws.glob("audio/artifacts/*")),
        *sorted(ws.glob("renders/final/*")),
        *sorted(ws.glob("renders/*.json")),
    ]
    before = _sha(immutable)
    timeline_bytes = (ws / "timeline.json").read_bytes()

    item = _track(store.read("timeline")["content"], "subtitle")[0]
    apply_patch(str(ws), _patch("subtitle_shift", "subtitle", item["ref"], 0.8,
                                (item["start"], item["end"])))

    assert _sha(immutable) == before  # 唯一允许变化：timeline
    assert (ws / "timeline.json").read_bytes() != timeline_bytes


# ── 验收 B：单跳 stale ───────────────────────────────────────────────

def test_single_hop_stale(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    assert store.is_stale("render_execution") is False
    assert store.is_stale("final_artifact") is False

    item = _track(store.read("timeline")["content"], "subtitle")[0]
    apply_patch(str(ws), _patch("subtitle_shift", "subtitle", item["ref"], 0.8,
                                (item["start"], item["end"])))

    assert store.current_version("timeline") == 2
    assert store.is_stale("render_execution") is True   # timeline v1 → v2
    assert store.is_stale("final_artifact") is True
    for aid in ("audio_manifest", "scene_ch_01_s01", "scene_ch_01_s02",
                "scene_ch_02_s01", "scene_ch_02_s02"):
        assert store.is_stale(aid) is False, aid  # 非时间事实消费者


# ── 验收 C：三 patch 行为 ────────────────────────────────────────────

def test_subtitle_shift_applied(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    doc = store.read("timeline")
    item = _track(doc["content"], "subtitle")[0]
    duration = item["end"] - item["start"]

    apply_patch(str(ws), _patch("subtitle_shift", "subtitle", item["ref"], 0.8,
                                (item["start"], item["end"])))

    moved = next(i for i in _track(store.read("timeline")["content"], "subtitle")
                 if i["ref"] == item["ref"])
    assert moved["start"] == pytest.approx(item["start"] + 0.8)
    assert moved["end"] == pytest.approx(item["end"] + 0.8)
    assert moved["end"] - moved["start"] == pytest.approx(duration)  # 时长不变


def test_scene_duration_chapter_absorption(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    doc = store.read("timeline")
    scenes = _track(doc["content"], "scene")
    target, follower = scenes[0], scenes[1]  # ch_01 前两个 scene
    chapter_end = _chapter_end(doc["content"], target)
    delta = round((chapter_end - target["end"]) / 2, 3)  # 章窗内安全
    audio_before = _track(doc["content"], "audio")

    apply_patch(str(ws), _patch("scene_duration_adjustment", "scene",
                                target["ref"], delta,
                                (target["start"], target["end"])))

    v2 = store.read("timeline")
    s1 = next(i for i in _track(v2["content"], "scene") if i["ref"] == target["ref"])
    s2 = next(i for i in _track(v2["content"], "scene") if i["ref"] == follower["ref"])
    assert s1["end"] - s1["start"] == pytest.approx(
        (target["end"] - target["start"]) + delta)   # target 时长 +delta
    assert s2["start"] == pytest.approx(s1["end"])    # 后序吸收顺延
    assert s2["end"] == pytest.approx(chapter_end)    # 章尾锚定 audio（不变）
    assert _track(v2["content"], "audio") == audio_before  # audio 完全不动


def test_scene_duration_rejects_chapter_last(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    scenes = _track(store.read("timeline")["content"], "scene")
    last = scenes[1]  # ch_01 章末 scene（无后序吸收者）
    with pytest.raises(ValueError, match="章末 scene"):
        apply_patch(str(ws), _patch("scene_duration_adjustment", "scene",
                                    last["ref"], 2.0,
                                    (last["start"], last["end"])))


def test_scene_duration_rejects_out_of_chapter(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    doc = store.read("timeline")
    scenes = _track(doc["content"], "scene")
    target = scenes[0]
    chapter_end = _chapter_end(doc["content"], target)
    with pytest.raises(ValueError, match="章窗"):
        # delta 超过章内剩余时长 → target 新 end 破 audio 章尾
        apply_patch(str(ws), _patch("scene_duration_adjustment", "scene",
                                    target["ref"], chapter_end - target["end"] + 1.0,
                                    (target["start"], target["end"])))


def test_alignment_start_only(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    doc = store.read("timeline")
    item = _track(doc["content"], "scene")[0]
    duration = item["end"] - item["start"]
    audio_before = _track(doc["content"], "audio")

    apply_patch(str(ws), _patch("audio_boundary_alignment", "scene", item["ref"],
                                0.5, (item["start"], item["end"])))

    v2 = store.read("timeline")
    moved = next(i for i in _track(v2["content"], "scene") if i["ref"] == item["ref"])
    assert moved["start"] == pytest.approx(item["start"] + 0.5)  # start 对齐
    assert moved["end"] == pytest.approx(item["end"])            # end 不动
    assert moved["end"] - moved["start"] == pytest.approx(duration - 0.5)
    assert _track(v2["content"], "audio") == audio_before        # audio 窗口不变
    assert v2["content"]["metadata"]["scene_allocation"]["status"] == "estimated"


# ── 验收 D：防重复 / 版本锚点 / before 校验 ──────────────────────────

def test_duplicate_apply_rejected(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    item = _track(store.read("timeline")["content"], "subtitle")[0]
    patch = _patch("subtitle_shift", "subtitle", item["ref"], 0.8,
                   (item["start"], item["end"]))
    patch_id = save_patch(str(ws), patch)  # 落盘 → 带 id 的消费链

    apply_patch(str(ws), load_patch(str(ws), patch_id))
    with pytest.raises(ValueError, match="已应用"):
        apply_patch(str(ws), load_patch(str(ws), patch_id))  # 第二次 → reject


def test_stale_base_version_rejected(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    item = _track(store.read("timeline")["content"], "subtitle")[0]
    apply_patch(str(ws), _patch("subtitle_shift", "subtitle", item["ref"], 0.8,
                                (item["start"], item["end"])))  # → v2
    item2 = _track(store.read("timeline")["content"], "subtitle")[1]
    with pytest.raises(ValueError, match="stale patch"):
        # 仍基于 v1 的 patch → reject（不 rebase）
        apply_patch(str(ws), _patch("subtitle_shift", "subtitle", item2["ref"], 0.3,
                                    (item2["start"], item2["end"]), version=1))


def test_before_mismatch_rejected(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    item = _track(store.read("timeline")["content"], "subtitle")[0]
    with pytest.raises(ValueError, match="不符"):
        # before 窗口与当前事实不符（时间线被外部修改）
        apply_patch(str(ws), _patch("subtitle_shift", "subtitle", item["ref"], 0.8,
                                    (item["start"] + 0.5, item["end"] + 0.5)))


# ── Proposal 接线（C-050 ⑧）─────────────────────────────────────────

def test_propose_accept_flow(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    item = _track(store.read("timeline")["content"], "subtitle")[0]
    patch = _patch("subtitle_shift", "subtitle", item["ref"], 0.8,
                   (item["start"], item["end"]))

    r = propose_correction(str(ws), patch)
    assert r["patch_id"] == "patch_001"
    assert r["proposal_id"].startswith("corr_subtitle_shift_")

    svc = ProposalService(str(ws))
    prop = svc.get(r["proposal_id"])
    assert prop["type"] == "correction"
    assert prop["decision_origin"] == "human"
    assert prop["target"] == {"artifact_id": "timeline"}

    res = accept_correction(str(ws), r["proposal_id"], svc=svc)
    assert res["timeline_version"] == 2 and res["status"] == "accepted"
    assert svc.get(r["proposal_id"])["status"] == "accepted"

    log_line = (ws / "session" / "decision_log.jsonl").read_text(encoding="utf-8") \
        .strip().splitlines()[-1]
    assert json.loads(log_line)["proposal"] == r["proposal_id"]  # C-035

    # 第二道防线：消费链先于 Proposal 层拦截重复 accept
    with pytest.raises(ValueError, match="已应用"):
        accept_correction(str(ws), r["proposal_id"], svc=svc)


def test_accept_non_correction_rejected(client, tmp_path):
    ws, store = _build_chain(client, tmp_path)
    svc = ProposalService(str(ws))
    svc.create({"proposal_id": "not_corr", "type": "creation",
                "target": {"artifact_id": "outline"}, "change_summary": "x",
                "impact_set": []})
    with pytest.raises(ValueError, match="非 correction"):
        accept_correction(str(ws), "not_corr", svc=svc)
