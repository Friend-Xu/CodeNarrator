"""services/scene_plan.py 单测 — Scene Planning 链路 + Anti-pattern 守卫。"""

import pytest

from src.core.artifacts import ArtifactStore
from src.services import materialize, outline, script
from src.services.scene_plan import (IntentValidator, ScenePlanner, apply_scene,
                                     generate_scene, generate_scene_candidate)


class FakeLLM:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def chat(self, *, messages, system, max_tokens):
        self.calls.append(messages)
        return self.responses.pop(0)


def _store_with_script(tmp_path):
    store = ArtifactStore(str(tmp_path / "ws"))
    p = tmp_path / "a.md"
    p.write_text("# 权限模式\n\n六种模式控制 Agent 访问。", encoding="utf-8")
    # 事实 LLM：无 LLM/失败不再产占位事实（2026-08-04）→ 流程测试需显式事实
    materialize.collect(str(p), store,
                        llm=FakeLLM(['[{"id":"f_001","statement":"六种模式控制 Agent 访问",'
                                     '"source_ref":"a.md"}]']))
    from src.services.proposal import ProposalService, accept_outline_proposal
    proposals = outline.propose_outlines(store, target_sec=120)
    svc = ProposalService(str(store.root))
    for pr in proposals:
        svc.create(pr)
    accept_outline_proposal(store, svc, proposals[0]["proposal_id"])
    script.write_script(store)
    return store


# ── Intent Validator ──────────────────────────────────────

def test_validator_rejects_bad_intent():
    with pytest.raises(ValueError):
        IntentValidator().validate({"intent": "自由文本", "key_message": "x"}, "正文")


def test_validator_signal_detection_is_bypass():
    v = IntentValidator()
    v.validate({"intent": "explain", "key_message": "x"},
               "两种模式对比一下，看差异在哪")
    assert "compare" in v.hints  # 信号旁路产生 hint
    assert v.conflicts  # 与 intent=explain 冲突 → suggestion（作者意图优先，不覆盖）
    assert v.hints == ["compare"]  # 不修改 intent


def test_validator_no_conflict_when_aligned():
    v = IntentValidator()
    v.validate({"intent": "compare", "key_message": "x"}, "对比两种模式的区别")
    assert v.conflicts == []


# ── Selection Matrix ──────────────────────────────────────

def test_matrix_default_and_hint_promotion():
    planner = ScenePlanner()
    v = IntentValidator()
    v.validate({"intent": "explain", "key_message": "x"}, "这里看代码实现")
    cands = planner.plan({"intent": "explain"}, "这里看代码实现", v)
    assert cands[0] == "code"  # hint 提升 show_impl → code 前置
    assert "statement" in cands  # 默认仍保留


def test_matrix_trigger_fallback_order():
    """触发条件不满足 → 降级优先（按候选顺序降复杂度，保留 intent）。"""
    planner = ScenePlanner()
    v = IntentValidator()
    v.validate({"intent": "show_evolution", "key_message": "x"}, "看看演进过程")
    cands = planner.plan({"intent": "show_evolution"}, "看看演进过程", v)
    assert cands == ["timeline", "flow", "statement"]  # 候选即降级顺序


# ── Anti-pattern 守卫 ────────────────────────────────────

def test_planner_requires_purpose_narration():
    """最高禁令：Planner 接口不接受 narration-only；无 narration→type 的路径。"""
    planner = ScenePlanner()
    with pytest.raises(TypeError):
        planner.plan("narration only")  # 签名强制 purpose + narration


def test_generator_fallback_when_no_llm():
    # 无 LLM → 确定性 fallback，类型合法且不抛错（generate_scene 不写盘，store 可空）
    step = {"purpose": {"key_message": "核心"}, "narration": "讲一下"}
    scene = generate_scene(None, None, step, ["statement", "code"])
    assert scene["type"] == "statement"
    assert scene["headline"] == "核心"


def test_generator_retries_with_feedback():
    """失败带错误反馈重试：第一次非法 → 第二次修正成功。"""
    store = None  # generate_scene 不依赖 store
    step = {"purpose": {"key_message": "核心"}, "narration": "讲一下"}
    llm = FakeLLM([
        "这不是 JSON",
        '{"type": "statement", "purpose": "核心", "headline": "H",'
        ' "body": [{"kind": "text", "content": "正文"}]}',
    ])
    scene = generate_scene(store, llm, step, ["statement"], max_retries=3)
    assert scene["type"] == "statement"
    assert len(llm.calls) == 2  # 失败后带错误反馈重试


def test_generator_exhausts_retries_then_fallback():
    store = None
    step = {"purpose": {"key_message": "核心"}, "narration": "讲一下"}
    llm = FakeLLM(["坏", "坏", "坏"])
    scene = generate_scene(store, llm, step, ["statement"], max_retries=3)
    assert scene["type"] == "statement"  # 全部失败 → fallback 保证不中断
    assert len(llm.calls) == 3


# ── scene 候选生成 + 治理 apply（M3 Phase 1）────────────────

def test_generate_candidate_no_write(tmp_path):
    """C-027 落地：候选生成不落资产——scene 创建必须经 Proposal → Human accept。"""
    store = _store_with_script(tmp_path)
    r = generate_scene_candidate(store, None, "n_001")
    assert r["candidate"]["type"] in {"statement", "code", "comparison", "flow",
                                      "timeline", "summary"}
    assert r["selection"]["origin"] in {"declared", "heuristic"}
    assert store.read("scene") is None  # 不落盘（越权路径不存在）


def test_apply_scene_creates_artifact(tmp_path):
    store = _store_with_script(tmp_path)
    r = generate_scene_candidate(store, None, "n_001")
    v = apply_scene(store, r["candidate"], "cr_scene_n_001")
    assert v == 1
    sc = store.read("scene")
    assert sc["generated_from"] == [{"artifact": "script", "version": 1,
                                     "step_id": "n_001"}]  # C-035 溯源：属于哪一步


def test_apply_scene_step_id_from_proposal_target(tmp_path):
    """提案 target 优先（比 proposal_id 约定更可信）：场景 belongs_to 提案声明的步。"""
    from src.services.proposal import ProposalService
    store = _store_with_script(tmp_path)
    svc = ProposalService(str(store.root))
    svc.create({"proposal_id": "cr_scene_n_005", "type": "creation",
                "target": {"artifact_id": "scene", "step_id": "n_005"},
                "change_summary": "x", "impact_set": [], "payload": {}})
    r = generate_scene_candidate(store, None, "n_005")
    apply_scene(store, r["candidate"], "cr_scene_n_005")
    assert store.read("scene")["generated_from"][0]["step_id"] == "n_005"


def test_generate_candidate_llm_output_validated(tmp_path):
    """LLM 输出带布局字段 → 强校验拒绝 → 反馈重试（候选层校验不变）。"""
    store = _store_with_script(tmp_path)
    llm = FakeLLM([
        '{"type": "statement", "purpose": "x", "headline": "H",'
        ' "body": [{"kind": "text", "content": "c"}], "x": 10, "y": 20}',  # 布局字段
        '{"type": "statement", "purpose": "x", "headline": "H",'
        ' "body": [{"kind": "text", "content": "c"}]}',
    ])
    r = generate_scene_candidate(store, llm, "n_001")
    assert r["candidate"]["type"] == "statement"
    assert len(llm.calls) == 2
