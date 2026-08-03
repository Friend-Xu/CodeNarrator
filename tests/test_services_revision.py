"""services/revision.py 单测 — Revision Candidate Generator（A-007）契约 + 生成 + 校验。

契约优先：LLM 输出 → Proposal → Version 的数据边界必须稳定（先契约测试后实现）。
"""

import pytest
from pydantic import ValidationError

from src.core.artifacts import ArtifactStore
from src.core.models import (RevisionCandidate, RevisionProposal,
                             RevisionTarget, RevisionValidation)
from src.services.revision import (RevisionCandidateGenerator,
                                   ScriptNarrationRevisionProvider,
                                   validate_candidate)

VALIDATION_OK = dict(entity_integrity="pass", numeric_integrity="pass",
                     length_check="pass", style_check="warn",
                     source_constraint="checked")


class _MockLLM:
    """确定性 mock：按序返回响应，耗尽后抛异常。"""

    def __init__(self, *responses):
        self._responses = list(responses)
        self.calls = []  # (system, user_content)

    def chat(self, *, messages, system, max_tokens=300):
        self.calls.append((system, messages[0]["content"]))
        if not self._responses:
            raise RuntimeError("no response left")
        return self._responses.pop(0)


def _store_with_step(tmp_path, narration="使用 MCP 协议连接外部工具"):
    store = ArtifactStore(str(tmp_path / "ws"))
    store.write("script", {
        "title": "t", "chapters": [{
            "id": "c1", "title": "c", "purpose": "p", "duration_sec": 30,
            "steps": [{"id": "n_001",
                       "purpose": {"intent": "explain", "key_message": "介绍 MCP"},
                       "narration": narration, "duration_sec": 8,
                       "visual_hint": "概念卡片"}]}]})
    return store


def _proposal(**over):
    base = dict(proposal_id="rev_narration_n_002", type="revision",
                target=dict(artifact_id="script", step_id="n_002", field="narration"),
                change_summary="narration 改写: x", impact_set=["scene", "audio", "subtitle"],
                payload=dict(old_value="old", new_value="new"),
                validation=VALIDATION_OK)
    base.update(over)
    return base


# ── 契约：Proposal 承载形态 ────────────────────────────────────────


def test_proposal_contract_shape():
    prop = RevisionProposal.model_validate(_proposal())
    d = prop.model_dump()
    assert d["target"] == {"artifact_id": "script", "step_id": "n_002", "field": "narration"}
    assert d["payload"] == {"old_value": "old", "new_value": "new"}  # C-022：payload 非 candidate
    assert d["validation"]["source_constraint"] == "checked"
    assert d["status"] == "proposed"


def test_proposal_payload_optional():
    # 无 payload（如直接修订值）也应合法；payload/validation 是 A-007 附带
    prop = RevisionProposal.model_validate(
        {k: v for k, v in _proposal().items() if k not in ("payload", "validation")})
    assert prop.payload is None and prop.validation is None


def test_validation_extra_forbid_rejects_model_internal_judgement():
    """Runtime 契约不含模型内部评价：confidence / ai_reason 必须被拒绝。"""
    with pytest.raises(ValidationError):
        RevisionValidation.model_validate({**VALIDATION_OK, "confidence": 0.92})
    with pytest.raises(ValidationError):
        RevisionValidation.model_validate({**VALIDATION_OK, "ai_reason": "..."})


def test_validation_value_domain():
    with pytest.raises(ValidationError):
        RevisionValidation.model_validate({**VALIDATION_OK, "entity_integrity": "maybe"})
    with pytest.raises(ValidationError):
        RevisionValidation.model_validate({**VALIDATION_OK, "source_constraint": "pass"})
    with pytest.raises(ValidationError):
        RevisionValidation.model_validate({**VALIDATION_OK, "style_check": "fail"})


def test_target_requires_step_id():
    with pytest.raises(ValidationError):
        RevisionTarget.model_validate({"artifact_id": "script", "field": "narration"})


def test_candidate_old_new_present():
    with pytest.raises(ValidationError):
        RevisionCandidate.model_validate({"old_value": "x"})


# ── Validator：确定性校验（A-007 语义分级） ──────────────────────────


def test_validator_entity_integrity():
    assert validate_candidate("使用 MCP 协议", "使用 MCP 协议连接").entity_integrity == "pass"
    v = validate_candidate("使用 MCP 协议", "使用连接工具")
    assert v.entity_integrity == "fail"  # MCP 被删除


def test_validator_numeric_integrity():
    assert validate_candidate("需要 3 个步骤", "需要 3 步").numeric_integrity == "pass"
    assert validate_candidate("需要 3 个步骤", "需要 4 个步骤").numeric_integrity == "fail"


def test_validator_length_check():
    assert validate_candidate("a", "x" * 60).length_check == "pass"
    assert validate_candidate("a", "x" * 61).length_check == "fail"


def test_validator_style_check_semi_deterministic():
    assert validate_candidate("a", "正常口语表达").style_check == "pass"
    assert validate_candidate("a", "该功能需要配置").style_check == "warn"  # 书面词


def test_validator_source_constraint_never_automated():
    # NO_INVENTED_CONTENT 不做语义判定：source_constraint 恒为 checked
    v = validate_candidate("a", "b")
    assert v.source_constraint == "checked"


# ── Generator：候选生成（M1 仅 script_step/narration） ──────────────


def test_generator_template_mode_fallback_original(tmp_path):
    store = _store_with_step(tmp_path)
    r = ScriptNarrationRevisionProvider(store, None).generate("n_001", "更口语")
    assert r["candidate"].old_value == r["candidate"].new_value
    assert "模板模式" in r["warning"]
    assert r["validation"].entity_integrity == "pass"


def test_generator_rejects_unsupported_provider(tmp_path):
    store = _store_with_step(tmp_path)
    gen = RevisionCandidateGenerator(store, None)
    with pytest.raises(ValueError, match="仅支持 script_step/narration"):
        gen.generate("script_step", "visual_hint", "n_001", "x")


def test_generator_returns_rewritten_candidate(tmp_path):
    store = _store_with_step(tmp_path)
    llm = _MockLLM("用 MCP 协议把外部工具接进来，就这么简单")
    r = ScriptNarrationRevisionProvider(store, llm).generate("n_001", "更口语")
    assert r["candidate"].new_value == "用 MCP 协议把外部工具接进来，就这么简单"
    assert r["candidate"].old_value != r["candidate"].new_value
    assert r["validation"].entity_integrity == "pass"
    assert "warning" not in r
    # 约束注入：system prompt 含 faithfulness 规则
    assert "不新增原文" in llm.calls[0][0]


def test_generator_retry_once_with_feedback(tmp_path):
    """校验失败 → 反馈注入重试一次 → 成功产出。"""
    store = _store_with_step(tmp_path)
    llm = _MockLLM("用协议连接工具", "用 MCP 协议把工具接进来")
    r = ScriptNarrationRevisionProvider(store, llm).generate("n_001", "更口语")
    assert r["candidate"].new_value == "用 MCP 协议把工具接进来"
    assert r["validation"].entity_integrity == "pass"
    assert "被拒绝" in llm.calls[1][1]  # 重试 prompt 带反馈


def test_generator_rejects_after_retry_failure(tmp_path):
    store = _store_with_step(tmp_path)
    llm = _MockLLM("用协议连接工具", "用协议直连")
    r = ScriptNarrationRevisionProvider(store, llm).generate("n_001", "更口语")
    assert "error" in r and "校验未通过" in r["error"]
    assert "candidate" not in r


def test_generator_fallback_on_llm_failure(tmp_path):
    store = _store_with_step(tmp_path)
    llm = _MockLLM()  # 无响应 → 抛异常
    r = ScriptNarrationRevisionProvider(store, llm).generate("n_001", "更口语")
    assert r["candidate"].new_value == "使用 MCP 协议连接外部工具"  # 原文
    assert "生成失败" in r["warning"]


def test_generator_defense_marker_retry(tmp_path):
    """复述指令/元思考 → 命中防御 marker → 换短 prompt 重试。"""
    store = _store_with_step(tmp_path)
    llm = _MockLLM("用户要求：更口语化。", "把 MCP 协议讲得更口语一点")
    r = ScriptNarrationRevisionProvider(store, llm).generate("n_001", "更口语")
    assert r["candidate"].new_value == "把 MCP 协议讲得更口语一点"
