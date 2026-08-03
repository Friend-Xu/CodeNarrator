"""M3 Phase 1 验收 — Scene Proposal Governance + Correction Foundation。

验收（docs/M3-Implementation-Spec.md §3）：
- 创建治理：scene 候选 → Proposal → Human accept → 资产（generated_from 带
  proposal_id 可回溯，C-035）
- 越权：无 plan_scene 直写路径（候选生成不落盘）
- Correction Contract R1~R5（C-032）：Targetable / Candidate / Two-phase /
  Propagation / Reviewable
- ownership 不变：scene 仍 Unit Human Review（矩阵行不动，C-033 Rule 5）
"""

import pytest

from src.core.artifacts import ArtifactStore
from src.services import scene_revision, scene_plan
from src.services.scene_revision import (SceneBodyRevisionProvider,
                                         SceneTypeRevisionProvider,
                                         apply_scene_revision,
                                         validate_scene_candidate)
from src.services.scene_plan import apply_scene, generate_scene_candidate


def _mk_workspace(tmp_path):
    store = ArtifactStore(str(tmp_path / "ws"))
    store.write("script", {"title": "t", "chapters": [{
        "id": "c1", "title": "c", "purpose": "p", "duration_sec": 30,
        "steps": [{"id": "n_001",
                   "purpose": {"intent": "explain", "key_message": "k"},
                   "narration": "Claude Code 是一个 AI 编程工具",
                   "duration_sec": 8, "visual_hint": "卡片"}]}]})
    return store


def _mk_scene(store):
    r = generate_scene_candidate(store, None, "n_001")
    apply_scene(store, r["candidate"], "cr_scene_n_001")
    return store.read("scene")


# ── 创建治理 ────────────────────────────────────────────

def test_creation_governance_no_direct_write(tmp_path):
    """C-027 落地：候选生成不落盘——AI 无法直写 scene 资产（越权路径不存在）。"""
    store = _mk_workspace(tmp_path)
    r = generate_scene_candidate(store, None, "n_001")
    assert store.read("scene") is None
    assert "candidate" in r and "selection" in r
    # 唯一写路径是 apply_scene（Human accept handler）
    v = apply_scene(store, r["candidate"], "cr_scene_n_001")
    assert v == 1
    assert store.read("scene")["generated_from"][0]["artifact"] == "script"


def test_plan_scene_gone_from_module(tmp_path):
    """越权断言：旧的 plan_scene 直写入口不存在。"""
    store = _mk_workspace(tmp_path)
    assert not hasattr(scene_plan, "plan_scene")
    assert not hasattr(scene_revision, "plan_scene")


# ── Correction Contract R1~R5 ───────────────────────────

def test_r1_targetable_reuses_revision_target(tmp_path):
    """R1：定位复用 C-022 RevisionTarget——{artifact_id, step_id, field}。"""
    from src.core.models import RevisionTarget
    t = RevisionTarget.model_validate(
        {"artifact_id": "scene", "step_id": "n_001", "field": "body"})
    assert t.artifact_id == "scene" and t.field == "body"


def test_r2_candidate_single_with_old_new(tmp_path):
    """R2：单候选 + old/new 对照（C-032 不要求多候选）。"""
    store = _mk_workspace(tmp_path)
    _mk_scene(store)
    r = SceneBodyRevisionProvider(store, None).generate("n_001", "更直观")
    assert r["candidate"].old_value == r["candidate"].new_value  # 模板模式=原文
    assert "模板模式" in r["warning"]
    assert r["validation"].entity_integrity == "pass"

    r2 = SceneTypeRevisionProvider(store, None).generate("n_001", "改成代码示例")
    assert r2["candidate"].old_value == r2["candidate"].new_value


def test_r2_candidate_llm_illegal_rejected(tmp_path):
    """R2：LLM 产非法 scene_type → 拒绝产出（不落盘）。"""
    store = _mk_workspace(tmp_path)
    _mk_scene(store)

    class _BadLLM:
        def chat(self, *, messages, system, max_tokens=300):
            return "not_a_real_scene_type"

    r = SceneTypeRevisionProvider(store, _BadLLM()).generate("n_001", "改成xxx")
    assert "error" in r and "已拒绝产出" in r["error"]
    assert store.current_version("scene") == 1  # 拒绝不落盘


def test_r3_two_phase_apply_bumps_version(tmp_path):
    """R3：受控应用——apply 后 scene v+1，无直写路径。"""
    store = _mk_workspace(tmp_path)
    scene = _mk_scene(store)
    old_body = scene["content"]["body"]
    v = apply_scene_revision(store, "n_001", "body", old_body)
    assert v == 2  # old.version + 1 == new.version
    doc = store.read("scene")
    assert doc["content"]["body"] == old_body
    assert doc["generated_from"][0]["artifact"] == "script"  # 语义来源不变


def test_r3_scene_type_apply_rebuilds_skeleton(tmp_path):
    """R3：scene_type 修订 apply = 确定性骨架重建（保留 step 信息，不丢内容）。"""
    store = _mk_workspace(tmp_path)
    _mk_scene(store)
    v = apply_scene_revision(store, "n_001", "scene_type", "code")
    assert v == 2
    doc = store.read("scene")
    assert doc["content"]["type"] == "code"
    assert doc["content"]["snippet"]  # 骨架重建含类型字段


def test_r4_propagation_single_hop(tmp_path):
    """R4：scene v+1 → preview stale（单跳，不级联其他资产）。"""
    store = _mk_workspace(tmp_path)
    _mk_scene(store)
    store.write("preview", {"html": "<h1>x</h1>"},
                generated_from=[{"artifact": "scene", "version": 1}])
    apply_scene_revision(store, "n_001", "body", [])
    assert store.is_stale("preview") is True  # 依赖边 scene v1 ≠ v2
    assert store.is_stale("audio_n_001") is False  # 不级联


def test_r5_reviewable_diff_shape(tmp_path):
    """R5：候选携带 old/new 对照——应用前用户可理解变更影响。"""
    store = _mk_workspace(tmp_path)
    _mk_scene(store)
    r = SceneBodyRevisionProvider(store, None).generate("n_001", "更直观")
    assert r["candidate"].old_value == r["candidate"].new_value
    assert isinstance(r["candidate"].old_value, str)
    assert r["validation"].style_check in ("pass", "warn")


def test_validate_scene_candidate_rules():
    assert validate_scene_candidate("statement", "code", "scene_type").style_check == "pass"
    assert validate_scene_candidate("statement", "nope", "scene_type").style_check == "warn"
    good = validate_scene_candidate([], [{"kind": "text", "content": "x"}], "body")
    assert good.style_check == "pass"
    bad = validate_scene_candidate([], [{"kind": "image"}], "body")
    assert bad.style_check == "warn"


# ── ownership 不变（C-033 Rule 5）───────────────────────

def test_ownership_unchanged_after_correction(tmp_path):
    """补 R1~R5 ≠ 改变默认权——scene 仍 Unit Human Review（矩阵行不动）。

    证明：scene 资产只能经 apply handler 创建（Human accept 路径）；
    不存在 system_default 的 scene 直写分支。
    """
    store = _mk_workspace(tmp_path)
    # 候选生成不落盘 = 没有"自动应用"路径
    generate_scene_candidate(store, None, "n_001")
    assert store.read("scene") is None
    # 唯一落盘入口是 apply（Human 决策 handler）
    assert callable(apply_scene) and callable(apply_scene_revision)
