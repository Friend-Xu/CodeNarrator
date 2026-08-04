"""修订候选生成器（A-007）— LLM 只产候选，人做创作决策，Runtime 管状态版本。

边界（规格冻结，Spec-ChangeLog A-007）：
- MCP 只暴露 rewrite_script_step_narration；内部经 provider 分发（M1 仅 narration）
- 输入 = Step Context（narration/purpose/visual_hint）+ 相关 facts/terms + 用户意图
- 输出 = RevisionCandidate + RevisionValidation；校验失败 → 不产出（重试一次）
- 候选不携带模型内部评价（无 confidence / ai_reason）
- LLM 不可用 / 生成失败 → 候选 = 原文 + warning（不落盘、不自动应用）
"""

import re

from src.core.artifacts import ArtifactStore
from src.core.models import RevisionCandidate, RevisionValidation
from src.utils.llm_text import DEFENSE_MARKERS, FORBIDDEN_WORDS, rewrite_with_guard

# 支持 provider 组合（M3 Phase 1：+ scene body/type；其余显式报错，防过早泛化）
SUPPORTED = {("script_step", "narration"), ("scene", "body"), ("scene", "scene_type")}

NARRATION_MAX_LEN = 60

_NUM_RE = re.compile(r"\d+(?:\.\d+)?")
_TERM_RE = re.compile(r"[A-Za-z][A-Za-z0-9_.\-/]*")

_REVISION_MARKERS = DEFENSE_MARKERS + ("修改意图", "修订助手", "候选口播")


def extract_terms(text: str) -> set[str]:
    """技术术语抽取：ASCII 词元（≥2 字符），用于实体保留校验与事实检索（A-007/A-009 共用）。"""
    return {m for m in _TERM_RE.findall(text) if len(m) >= 2}


def validate_candidate(old: str, new: str) -> RevisionValidation:
    """约束检查（语义分级：确定性 pass/fail；style 半确定 warn；source 仅 checked）。

    不虚假自动化 NO_INVENTED_CONTENT：source_constraint 恒为 checked，
    语义真实性由人审兜底（A-007 冻结）。
    """
    missing = sorted(t for t in extract_terms(old) if t not in new)
    missing_nums = sorted(n for n in _NUM_RE.findall(old) if n not in new)
    return RevisionValidation(
        entity_integrity="fail" if missing else "pass",
        numeric_integrity="fail" if missing_nums else "pass",
        length_check="fail" if len(new) > NARRATION_MAX_LEN else "pass",
        style_check="warn" if any(w in new for w in FORBIDDEN_WORDS) else "pass",
    )


def _validation_reasons(v: RevisionValidation) -> str:
    fails = [k for k in ("entity_integrity", "numeric_integrity", "length_check")
             if getattr(v, k) == "fail"]
    return "；".join(fails) if fails else ""


def _find_step(store: ArtifactStore, step_id: str) -> dict:
    sc = store.read("script")
    if not sc:
        raise RuntimeError("script 不存在，先 write_script")
    for ch in sc["content"]["chapters"]:
        for s in ch["steps"]:
            if s["id"] == step_id:
                return s
    raise KeyError(f"step 不存在: {step_id}")


def _related_facts(store: ArtifactStore, narration: str) -> tuple[list[dict], list[str]]:
    """相关事实检索：按 narration 术语交集从 knowledge 取，不整包发送（A-007 边界 4）。"""
    terms = extract_terms(narration)
    kn = store.read("knowledge")
    if not kn:
        return [], sorted(terms)
    facts = [f for f in kn["content"].get("facts", [])
             if extract_terms(f["statement"]) & terms]
    return facts[:5], sorted(terms)


_SYSTEM_PROMPT = (
    "你是技术视频口播修订助手。\n\n"
    "任务：根据用户修改意图生成候选 narration。\n\n"
    "必须遵守：\n"
    "1. 不新增原文和事实来源不存在的信息\n"
    "2. 不删除关键技术实体（术语、API、命令）\n"
    "3. 数字、版本号、命令、API 名称必须保持\n"
    "4. 保留原始表达目的\n"
    "5. 输出适合口播的自然语言（口语化、不超过 60 字、禁书面词：该/需/进行/由于）\n\n"
    "如果无法满足修改要求，保持原文。\n\n"
    "只输出改写后的正文，不要任何前言、解释或引号。"
)


def _context_prompt(step: dict, intent: str, facts: list[dict], terms: list[str],
                    feedback: str = "") -> str:
    purpose = step["purpose"]
    lines = [
        f"原口播：{step['narration']}",
        f"步骤目的：{purpose.get('intent', '?')} — {purpose.get('key_message', '?')}",
        f"视觉提示：{step.get('visual_hint', '')}",
    ]
    if facts:
        lines.append("相关事实（不得违背）：")
        lines += [f"- {f['statement']}（来源：{f['source_ref']}）" for f in facts]
    if terms:
        lines.append(f"必须保留的技术实体：{' / '.join(terms)}")
    lines.append(f"用户修改意图：{intent}")
    if feedback:
        lines.append(f"上轮候选被拒绝：{feedback}。请修正后重新输出。")
    return "\n".join(lines)


class ScriptNarrationRevisionProvider:
    """M1 唯一 provider：script_step 的 narration 字段修订候选。"""

    kind = ("script_step", "narration")

    def __init__(self, store: ArtifactStore, llm):
        self._store = store
        self._llm = llm

    def generate(self, step_id: str, intent: str) -> dict:
        step = _find_step(self._store, step_id)
        old = step["narration"]
        facts, terms = _related_facts(self._store, old)

        if self._llm is None:
            return {"candidate": RevisionCandidate(old_value=old, new_value=old),
                    "validation": validate_candidate(old, old),
                    "warning": "模板模式（LLM 不可用），候选=原文"}

        new = rewrite_with_guard(
            self._llm, system=_SYSTEM_PROMPT, fallback=old, markers=_REVISION_MARKERS,
            prompts=[_context_prompt(step, intent, facts, terms),
                     f"写一句中文口播改写：{old}。意图：{intent}。只输出正文。"])

        if new == old:
            return {"candidate": RevisionCandidate(old_value=old, new_value=old),
                    "validation": validate_candidate(old, old),
                    "warning": "生成失败，保持原文"}

        validation = validate_candidate(old, new)
        reasons = _validation_reasons(validation)
        if reasons:
            # 约束体系层级 3：失败信息注入 prompt 重试一次
            new = rewrite_with_guard(
                self._llm, system=_SYSTEM_PROMPT, fallback=old, markers=_REVISION_MARKERS,
                prompts=[_context_prompt(step, intent, facts, terms, feedback=reasons)])
            if new == old:
                return {"error": f"候选校验未通过（{reasons}），重试失败，已拒绝产出"}
            validation = validate_candidate(old, new)
            reasons = _validation_reasons(validation)

        if reasons:
            return {"error": f"候选校验未通过（{reasons}），已拒绝产出"}
        return {"candidate": RevisionCandidate(old_value=old, new_value=new),
                "validation": validation}


class RevisionCandidateGenerator:
    """内部泛化边界：provider 分发；M1 仅 script_step/narration，其余显式报错。

    M3 Phase 1：scene 修订 provider 注册（SceneBody/SceneType，C-032 R2）。
    """

    def __init__(self, store: ArtifactStore, llm):
        self._providers = {
            ScriptNarrationRevisionProvider.kind: ScriptNarrationRevisionProvider(store, llm)}
        # scene provider 动态注册（避免 revision.py 与 scene_plan 循环依赖）
        from src.services.scene_revision import (SceneBodyRevisionProvider,
                                                 SceneTypeRevisionProvider)
        self._providers[SceneBodyRevisionProvider.kind] = SceneBodyRevisionProvider(store, llm)
        self._providers[SceneTypeRevisionProvider.kind] = SceneTypeRevisionProvider(store, llm)

    def generate(self, artifact_type: str, field: str, step_id: str, intent: str) -> dict:
        provider = self._providers.get((artifact_type, field))
        if provider is None:
            raise ValueError(f"不支持 {(artifact_type, field)}")
        return provider.generate(step_id, intent)
