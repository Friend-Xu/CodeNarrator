"""Scene Handoff（M4-02，C-042）服务测试。

链路：scene_plan step → propose_scene_from_plan（确定性映射）→
accept（apply_scene 分派 per-step 资产）→ revision（per-step 修订）。
"""

import json

import pytest

from src.core.artifacts import ArtifactStore
from src.modules.preset_registry import PresetRegistry
from src.services.proposal import ProposalService
from src.services.scene_handoff import propose_scene_from_plan
from src.services.scene_plan import apply_scene
from src.services.scene_revision import apply_scene_revision


def _module_ws(tmp_path, steps=None):
    """模块管线 workspace：scene_plan.json + planning/script.json（文件，非资产）。"""
    steps = steps or [
        {"step_id": "ch_01_s01", "type": "text", "title": "权限模式概述",
         "narration_ref": "n_001"},
        {"step_id": "ch_01_s02", "type": "diagram", "title": "权限边界",
         "narration_ref": "n_002"},
        {"step_id": "ch_01_s03", "type": "code", "title": "运行命令",
         "narration_ref": "n_003"},
    ]
    plan = {"scene_plan_id": "权限模式", "chapters": [
        {"chapter_id": "ch_01", "theme": "gentleman", "steps": steps}]}
    scenes = tmp_path / "scenes"
    scenes.mkdir(parents=True, exist_ok=True)
    (scenes / "scene_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    planning = tmp_path / "planning"
    planning.mkdir(parents=True, exist_ok=True)
    script = {"script_id": "权限模式", "sections": [{
        "section_id": "ch_01", "title": "章节一",
        "narration": [{"id": "n_001", "text": "六种模式控制访问。",
                       "target_seconds": 8},
                      {"id": "n_002", "text": "边界决定哪些操作被允许。",
                       "target_seconds": 8},
                      {"id": "n_003", "text": "执行 claude 命令时按模式授权。",
                       "target_seconds": 8}]}]}
    (planning / "script.json").write_text(
        json.dumps(script, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def _store(tmp_path) -> ArtifactStore:
    return ArtifactStore(str(tmp_path))


def _preset(preset_id="technical_explainer"):
    return PresetRegistry().get(preset_id)


def _handoff_proposal(store, step_id, preset=None) -> dict:
    from src.services.proposal import ProposalService
    result = propose_scene_from_plan(store, step_id, preset=preset)
    svc = ProposalService(str(store.root))
    svc.create({"proposal_id": result["proposal_id"], "type": "creation",
                "target": {"artifact_id": "scene", "step_id": step_id},
                "change_summary": f"Scene {step_id} handoff",
                "impact_set": ["scene", "render_manifest"],
                "payload": result["payload"],
                "decision_origin": "system_default"})
    return result


# ── propose_scene_from_plan ──────────────────────────────────────────

def test_handoff_text_step_maps_to_statement(tmp_path):
    store = _store(_module_ws(tmp_path))
    r = propose_scene_from_plan(store, "ch_01_s01")
    assert r["proposal_id"] == "cr_scene_ch_01_s01"
    p = r["payload"]
    assert p["scene_id"] == "ch_01_s01"
    assert p["description"] == "权限模式概述"
    assert p["scene"]["type"] == "statement"
    assert p["scene"]["headline"] == "权限模式概述"
    assert p["scene"]["body"][0]["content"] == "六种模式控制访问。"  # narration 注入
    assert p["selection"]["origin"] == "system_default"


def test_handoff_diagram_step_maps_to_flow(tmp_path):
    store = _store(_module_ws(tmp_path))
    r = propose_scene_from_plan(store, "ch_01_s02")
    assert r["payload"]["scene"]["type"] == "flow"
    assert len(r["payload"]["scene"]["nodes"]) >= 2


def test_handoff_code_step_downgrades_to_statement(tmp_path):
    """code 无代码原文 → 降级 statement（不虚构 snippet，NO_INVENTED_CONTENT）。"""
    store = _store(_module_ws(tmp_path))
    r = propose_scene_from_plan(store, "ch_01_s03")
    assert r["payload"]["scene"]["type"] == "statement"
    assert "snippet" not in r["payload"]["scene"]


def test_handoff_unknown_step_rejected(tmp_path):
    store = _store(_module_ws(tmp_path))
    with pytest.raises(KeyError):
        propose_scene_from_plan(store, "ch_99_s99")


def test_handoff_no_plan_rejected(tmp_path):
    store = _store(tmp_path)
    with pytest.raises(RuntimeError, match="scene_plan"):
        propose_scene_from_plan(store, "ch_01_s01")


def test_handoff_preset_visual_direction_snapshot(tmp_path):
    store = _store(_module_ws(tmp_path))
    r = propose_scene_from_plan(store, "ch_01_s01",
                                preset=_preset("documentary_story"))
    vd = r["payload"]["visual_direction"]
    assert vd["layout"] == "fullscreen" and vd["typography"] == "serif"
    assert vd["illustration_style"] == "abstract"


def test_handoff_candidate_validated(tmp_path):
    """候选经 parse_scene 强校验（extra=forbid）——非法结构不可能落提案。"""
    store = _store(_module_ws(tmp_path))
    for sid in ("ch_01_s01", "ch_01_s02", "ch_01_s03"):
        r = propose_scene_from_plan(store, sid)
        assert "layout" not in r["payload"]["scene"]  # 视觉字段被 schema 拒绝


# ── accept：apply_scene 分派 per-step 资产 ────────────────────────────

def test_apply_handoff_writes_per_step_asset(tmp_path):
    """payload.scene_id → scene_<step_id> 资产（M4-02）；无 script 资产也可落。"""
    store = _store(_module_ws(tmp_path))
    r = _handoff_proposal(store, "ch_01_s01", preset=_preset())
    v = apply_scene(store, r["payload"]["scene"], r["proposal_id"])
    assert v == 1
    doc = store.read("scene_ch_01_s01")
    assert doc is not None and doc["content"]["type"] == "statement"
    assert store.read("scene") is None  # 不写 M1 单资产


def test_apply_m1_asset_unchanged(tmp_path):
    """payload 无 scene_id → M1 单资产 "scene"（回归锚点）。"""
    store = _store(tmp_path)
    from src.services.scene_plan import generate_scene_candidate
    (tmp_path / "script.json").parent.mkdir(exist_ok=True)
    store.write("script", {"title": "t", "chapters": [{
        "id": "c1", "title": "c", "purpose": "p", "duration_sec": 30,
        "steps": [{"id": "n_001",
                   "purpose": {"intent": "explain", "key_message": "k"},
                   "narration": "x", "duration_sec": 8, "visual_hint": "卡"}]}]})
    r = generate_scene_candidate(store, None, "n_001")
    v = apply_scene(store, r["candidate"], "cr_scene_n_001")
    assert v == 1
    assert store.read("scene") is not None


def test_accept_chain_via_proposal(tmp_path):
    """完整治理链：propose（system_default）→ accept → scene_<step> v1。"""
    store = _store(_module_ws(tmp_path))
    r = _handoff_proposal(store, "ch_01_s01", preset=_preset())
    svc = ProposalService(str(store.root))
    prop = svc.get(r["proposal_id"])
    assert prop["decision_origin"] == "system_default"
    assert prop["status"] == "proposed"
    v = apply_scene(store, prop["payload"]["scene"], r["proposal_id"])
    svc.transition(r["proposal_id"], "accepted")
    assert v == 1
    assert svc.get(r["proposal_id"])["status"] == "accepted"
    assert store.current_version("scene_ch_01_s01") == 1


# ── revision：per-step 资产修订（验收 3 锚点）───────────────────────────

def _accepted_scene(store, step_id="ch_01_s01"):
    r = _handoff_proposal(store, step_id, preset=_preset())
    apply_scene(store, r["payload"]["scene"], r["proposal_id"])
    return r


def test_revision_body_on_per_step_asset(tmp_path):
    """scene v1 → body 修订 → v2（per-step 资产版本递增）。"""
    store = _store(_module_ws(tmp_path))
    _accepted_scene(store)
    v = apply_scene_revision(
        store, "ch_01_s01", "body",
        json.dumps([{"kind": "text", "content": "改写的正文"}],
                   ensure_ascii=False))
    assert v == 2
    doc = store.read("scene_ch_01_s01")
    assert doc["version"] == 2
    assert doc["content"]["body"][0]["content"] == "改写的正文"
    # M1 单资产不受影响
    assert store.read("scene") is None


def test_revision_scene_type_on_per_step_asset(tmp_path):
    """scene_type 修订 → 骨架重建（保留 step 信息），v2。"""
    store = _store(_module_ws(tmp_path))
    _accepted_scene(store)
    v = apply_scene_revision(store, "ch_01_s01", "scene_type", "flow")
    assert v == 2
    doc = store.read("scene_ch_01_s01")
    assert doc["content"]["type"] == "flow"
    assert doc["content"]["purpose"] == "权限模式概述"  # step 信息保留
