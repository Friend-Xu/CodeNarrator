"""Creative Intent Consistency Check（A-010 Phase 3，C-033 原则）。

规则检查，不是质量评分：检查 Intent → Generation Output 是否明显冲突。
确定性：输入仅限 preset 字段 + 产出文本（narration/hook）；
禁止 confidence / score / ranking。findings 非阻断（warn 语义）。

Rule set v1:
- R1 hook_opening: 开场钩子与 hook_strategy 冲突
  （none 却有开场钩子 / 有策略却无钩子 / 钩子类型 marker 不匹配）
- R2 sentence_length: sentence_style=short 但存在超长句（>40 字）
- R3 analogy: analogy=false 但口播使用类比标记
"""

from __future__ import annotations

from src.models.narrative_ir import ProjectIR

CHECK_RULES = ("hook_opening", "sentence_length", "analogy")

# 各钩子策略的确定性 marker（命中任一即视为符合类型；none 无 marker）
_HOOK_MARKERS = {
    "problem_first": ("有没有", "最坑", "烦", "头疼", "踩过"),
    "question_first": ("为什么", "怎么", "如何", "？", "?"),
    "contrast_first": ("以为", "其实", "真相", "相反"),
    "story_first": ("有一次", "那天", "当时", "一开始", "我遇到", "突然"),
}

_ANALOGY_MARKERS = ("就像", "好比", "如同", "相当于", "有点像")

_LONG_SENTENCE_CHARS = 40  # short 句式下超长句阈值（口播规则约 25 字，放宽防误报）


def _sentences(text: str) -> list[str]:
    import re
    return [s.strip() for s in re.split(r"[。！？!?；;]", text) if s.strip()]


def check_consistency(ir: ProjectIR, preset: dict | None) -> list[dict]:
    """preset 意图 vs 生成产出一致性检查。返回 findings；空列表 = 无冲突。"""
    if not preset:
        return []
    findings: list[dict] = []
    n = preset.get("narrative_direction", {})
    if n.get("hook_strategy") is not None:
        findings.extend(_check_hook_opening(ir, n["hook_strategy"]))
    if n.get("sentence_style") == "short":
        findings.extend(_check_sentence_length(ir))
    if n.get("analogy") is False:
        findings.extend(_check_analogy(ir))
    return findings


def _check_hook_opening(ir: ProjectIR, hook_strategy: str) -> list[dict]:
    nodes = ir.all_nodes()
    if not nodes:
        return []
    first = nodes[0]
    hook = (first.hook or "").strip()
    if hook_strategy == "none":
        if hook:
            return [{"rule": "hook_opening", "node_id": first.id,
                     "message": f"hook_strategy=none（第一句直接讲核心事实）"
                                f"但生成了开场钩子: {hook[:40]}"}]
        return []
    if not hook:
        return [{"rule": "hook_opening", "node_id": first.id,
                 "message": f"hook_strategy={hook_strategy} 但 n_001 无开场钩子"}]
    markers = _HOOK_MARKERS.get(hook_strategy, ())
    if markers and not any(m in hook for m in markers):
        return [{"rule": "hook_opening", "node_id": first.id,
                 "message": f"开场钩子与 hook_strategy={hook_strategy} 类型不符: {hook[:40]}"}]
    return []


def _check_sentence_length(ir: ProjectIR) -> list[dict]:
    findings = []
    for node in ir.all_nodes():
        for s in _sentences(node.narration_text):
            if len(s) > _LONG_SENTENCE_CHARS:
                findings.append({
                    "rule": "sentence_length", "node_id": node.id,
                    "message": f"sentence_style=short（短句为主）但存在 {len(s)} 字长句: {s[:40]}"})
                break  # 每节点一条即可
    return findings


def _check_analogy(ir: ProjectIR) -> list[dict]:
    findings = []
    for node in ir.all_nodes():
        if any(m in node.narration_text for m in _ANALOGY_MARKERS):
            findings.append({
                "rule": "analogy", "node_id": node.id,
                "message": f"analogy=false（直述为主）但口播使用类比标记: {node.narration_text[:40]}"})
    return findings
