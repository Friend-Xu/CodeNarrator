"""脚本写作（Core Service）：初稿 + 步级字段级改写循环 — 对齐 UserWorkflow 4。

M1 改写 = 步级字段级修改（narration / visual_hint / duration_sec），走 Revision
Proposal 流（propose → apply）；全文重写为 M3（UserWorkflow 4.2 愿景标注）。

A-009 步计划生成（2026-08-05）：初稿 = 章节 → 步计划（LLM 产 JSON：每步
key_message / intent / duration_sec / visual_hint / fact_refs）→ 逐步生成
narration（注入章节目的 + 相关事实 + 前步口播 + 风格规范）。计划解析/校验失败 →
重试一次 → 模板计划（3 步模板，兼容旧行为）；LLM 不可用 → 模板计划。
ScriptStep.fact_refs 落盘 —— 防编造链完整（步 → 事实 → 素材源引用）。

Feedback Impact（字段级映射优先）：改 narration → scene/audio/subtitle 失效；
改 duration → 只重排时间线；改 visual_hint → 只重渲染 scene。
"""

import json
import re

from src.core.artifacts import ArtifactStore
from src.core.models import INTENTS, Chapter, Script, ScriptStep, StepPurpose
from src.services.revision import extract_terms
from src.utils.llm_text import DEFENSE_MARKERS, FORBIDDEN_WORDS, rewrite_with_guard

STEP_FIELDS = {"narration", "visual_hint", "duration_sec"}

# 字段级影响映射（Feedback Impact，方案书 7.372）
FIELD_IMPACT = {
    "narration": ["scene", "audio", "subtitle"],
    "visual_hint": ["scene"],
    "duration_sec": ["timeline"],  # M1 无 timeline 资产，仅影响调度
}

_MIN_PLAN_STEPS, _MAX_PLAN_STEPS = 2, 6
_PLAN_STEP_DUR_MIN, _PLAN_STEP_DUR_MAX = 6, 20
_PLAN_MAX_FACTS = 6

_INTENT_HINTS = {
    "explain": "解释一个概念",
    "compare": "对比两个事物",
    "show_impl": "展示具体实现或操作",
    "show_relation": "展示关系或流程",
    "show_evolution": "展示演进或历史",
    "recap": "回顾收束要点",
}


def write_script(store: ArtifactStore, llm=None) -> int:
    """大纲 → 初稿（A-009：章节步计划 → 逐步生成 narration）。"""
    outline = store.read("outline")
    if not outline:
        raise RuntimeError("outline 不存在，先选择大纲")
    oc = outline["content"]

    # Step id 全片全局唯一（Step = 最小创作单元；修订按 id 定位，跨章不得同名）
    counter = iter(range(1, 10000))
    chapters = []
    for ch in oc["chapters"]:
        facts = _facts_for_chapter(store, ch)
        plan = _plan_steps(ch, facts, llm)
        steps = []
        prev = ""
        for p in plan:
            narration = _narration(ch, p, prev, facts, llm)
            steps.append(ScriptStep(
                id=f"n_{next(counter):03d}",
                purpose=StepPurpose(intent=p["intent"], key_message=p["key_message"]),
                narration=narration,
                duration_sec=p["duration_sec"],
                visual_hint=p.get("visual_hint", ""),
                fact_refs=list(p.get("fact_refs", [])),
            ))
            prev = narration  # 前步口播注入（连贯性，A-009）
        chapters.append(Chapter(id=ch["id"], title=ch["title"], purpose=ch["purpose"],
                                duration_sec=ch["duration_sec"], steps=steps))

    script = Script(title=oc["title"], chapters=chapters)
    return store.write("script", script.model_dump(),
                       generated_from=[{"artifact": "outline",
                                        "version": store.current_version("outline")}])


# ── 章节步计划（A-009）：计划先行，步数/要点/时长/视觉/事实由内容决定 ────────

def _intent_hints_text() -> str:
    return "；".join(f"{k}（{v}）" for k, v in _INTENT_HINTS.items())


_PLAN_SYSTEM = (
    "你是技术讲解视频的脚本规划者。你的任务：为一个章节规划 2-6 个讲解步。\n\n"
    "必须遵守：\n"
    "1. 只基于 <facts> 中给出的事实规划，不新增事实\n"
    "2. duration_sec 按该步内容量估算（6-20 秒），全章总时长不超过章节预算\n"
    "3. fact_refs 只能引用 <facts> 中存在的 id，每步标注该步依据的事实\n"
    "4. key_message 是给作者看的要点摘要，不是口播文案\n"
    f"5. intent 必须取自封闭表：{_intent_hints_text()}\n\n"
    "只输出 JSON 数组本身，不要任何前言、解释或 markdown 围栏。"
)


def _facts_for_chapter(store: ArtifactStore, ch: dict,
                       limit: int = _PLAN_MAX_FACTS) -> list[dict]:
    """相关事实检索：按章节 title+purpose 术语交集从 knowledge 取（复用 A-007 terms）。"""
    kn = store.read("knowledge")
    if not kn:
        return []
    terms = extract_terms(f"{ch.get('title', '')} {ch.get('purpose', '')}")
    if not terms:
        return []
    facts = [f for f in kn["content"].get("facts", [])
             if not f.get("excluded") and extract_terms(f["statement"]) & terms]
    return facts[:limit]


def _template_plan(ch: dict) -> list[dict]:
    """模板步计划（降级路径，与旧行为一致：3 步 explain / 8s / 默认视觉提示）。"""
    return [
        {"key_message": f"{ch['title']} 第 {i} 点", "intent": "explain",
         "duration_sec": 8, "visual_hint": "概念卡片 + 关键行高亮", "fact_refs": []}
        for i in range(1, 4)
    ]


def _plan_prompt(ch: dict, facts: list[dict], feedback: str = "") -> str:
    lines = [f"<chapter>章节《{ch['title']}》：{ch.get('purpose', '')}，"
             f"时长预算 {ch['duration_sec']} 秒</chapter>",
             "<facts>本章节可引用的事实："]
    if facts:
        lines += [f"- [{f['id']}] {f['statement']}（来源：{f.get('source_ref', '')}）"
                  for f in facts]
    else:
        lines.append("- （无——不要编造事实）")
    lines.append("</facts>")
    lines.append('输出 JSON 数组（2-6 项）：'
                 '[{"key_message": "本步要点", "intent": "explain", '
                 '"duration_sec": 8, "visual_hint": "画面提示", '
                 '"fact_refs": ["f_001"]}]')
    if feedback:
        lines.append(f"上轮输出不合格：{feedback}。请修正后重新输出。")
    return "\n".join(lines)


def _parse_plan(resp, facts: list[dict]) -> list[dict] | None:
    """解析 + 确定性校验：JSON 数组、步数范围、intent 封闭表、时长范围、fact_refs 溯源。"""
    if not resp:
        return None
    text = resp.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)  # 防御：剥离围栏
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, list) or not (_MIN_PLAN_STEPS <= len(data) <= _MAX_PLAN_STEPS):
        return None
    fact_ids = {f["id"] for f in facts}
    plan = []
    for item in data:
        if not isinstance(item, dict):
            return None
        intent = str(item.get("intent", ""))
        if intent not in INTENTS:
            return None
        try:
            dur = int(item["duration_sec"])
        except (KeyError, TypeError, ValueError):
            return None
        if not (_PLAN_STEP_DUR_MIN <= dur <= _PLAN_STEP_DUR_MAX):
            return None
        key_message = str(item.get("key_message", "")).strip()
        if not key_message:
            return None
        refs = [str(r) for r in item.get("fact_refs", [])]
        if not all(r in fact_ids for r in refs):
            return None
        plan.append({"key_message": key_message, "intent": intent, "duration_sec": dur,
                     "visual_hint": str(item.get("visual_hint", "")).strip(),
                     "fact_refs": refs})
    return plan


def _plan_steps(ch: dict, facts: list[dict], llm) -> list[dict]:
    """章节 → 步计划：LLM 产 JSON → 确定性校验；失败重试一次 → 模板计划（层级 3/5）。"""
    if llm is None:
        return _template_plan(ch)
    prompts = [_plan_prompt(ch, facts),
               _plan_prompt(ch, facts, feedback="JSON 解析或字段校验未通过（intent 封闭表 / "
                                                "时长 6-20 / fact_refs 必须存在）")]
    for prompt in prompts:
        try:
            resp = llm.chat(messages=[{"role": "user", "content": prompt}],
                            system=_PLAN_SYSTEM, max_tokens=1024)
        except Exception:
            continue
        plan = _parse_plan(resp, facts)
        if plan is not None:
            return plan
    return _template_plan(ch)


# ── 逐步 narration（A-009：注入章节目的 + 本步计划 + 事实 + 前步 + 风格规范）──

_NARRATION_SYSTEM = (
    "你是技术讲解视频的口播作者。\n\n"
    "风格规范（写给人耳，不写给纸面）：\n"
    "1. 口语化；短句为主，每句 15 字左右，避免长句\n"
    "2. 面向观众用第二人称「你」\n"
    f"3. 禁书面词：{' / '.join(FORBIDDEN_WORDS)}\n"
    "4. 不超过 60 字\n"
    "5. 只依据注入事实讲述，不得编造事实来源中不存在的信息\n\n"
    "只输出口播正文本身，不要任何前言、解释或引号。"
)

_NARRATION_MARKERS = DEFENSE_MARKERS + ("口播作者", "风格规范")


def _narration_prompt(ch: dict, plan: dict, prev: str, facts: list[dict]) -> str:
    lines = [f"<context>章节《{ch['title']}》：{ch.get('purpose', '')}</context>",
             f"<step>本步要点：{plan['key_message']}；讲解意图：{plan['intent']}；"
             f"时长：{plan['duration_sec']} 秒；画面：{plan['visual_hint']}</step>"]
    if facts:
        lines.append("<facts>可引用的事实：")
        lines += [f"- {f['statement']}（来源：{f.get('source_ref', '')}）" for f in facts]
        lines.append("</facts>")
    if prev:
        lines.append(f"<prev>前一步口播：{prev}</prev>——衔接自然，不重复上一步已说的内容")
    return "\n".join(lines)


def _narration(ch: dict, plan: dict, prev: str, facts: list[dict], llm) -> str:
    return rewrite_with_guard(
        llm,
        system=_NARRATION_SYSTEM,
        prompts=[_narration_prompt(ch, plan, prev, facts),
                 f"写一句 ≤60 字的中文口播：{plan['key_message']}。只输出这句话本身。"],
        fallback=f"这一点的关键是：{plan['key_message']}，记住核心用法就够了。",
        markers=_NARRATION_MARKERS,
    )


def impact_analysis(step_id: str, field: str) -> list[str]:
    """影响分析：字段级映射（改了 narration → scene/audio/subtitle 失效）。"""
    if field not in STEP_FIELDS:
        raise ValueError(f"M1 只支持字段级修改: {sorted(STEP_FIELDS)}")
    return FIELD_IMPACT[field]


def _step_field(store: ArtifactStore, step_id: str, field: str) -> str:
    sc = store.read("script")
    if not sc:
        raise RuntimeError("script 不存在")
    for ch in sc["content"]["chapters"]:
        for s in ch["steps"]:
            if s["id"] == step_id:
                return str(s.get(field, ""))
    raise KeyError(f"step 不存在: {step_id}")


def propose_revision(store: ArtifactStore, step_id: str, field: str, value,
                     payload=None, validation=None) -> dict:
    """【propose 端】修订提案：影响分析 + 变更摘要，不落盘。

    payload/validation（C-022）：审批载体（{old_value, new_value}）与约束检查
    结果随提案承载；无候选生成器时自动构建 old/new（payload 恒存在，apply 统一消费）。
    """
    impact = impact_analysis(step_id, field)
    if payload is None:
        payload = {"old_value": _step_field(store, step_id, field), "new_value": value}
    return {
        "proposal_id": f"rev_{field}_{step_id}",  # 解析：rsplit("_", 2) → field, step_id
        "type": "revision",
        "target": {"artifact_id": "script", "step_id": step_id, "field": field},
        "change_summary": f"{field} 改写: {str(value)[:40]}",
        "impact_set": impact,
        "payload": payload,
        "validation": validation,
    }


def apply_revision(store: ArtifactStore, step_id: str, field: str, value) -> int:
    """【apply 端】确认后应用：步级字段级改写 → script v+1（仅该步下游失效）。"""
    if field not in STEP_FIELDS:
        raise ValueError(f"M1 只支持字段级修改: {sorted(STEP_FIELDS)}")

    cur = store.read("script")
    if not cur:
        raise RuntimeError("script 不存在")
    script = Script.model_validate(cur["content"])
    found = False
    for ch in script.chapters:
        for s in ch.steps:
            if s.id == step_id:
                if field == "duration_sec":
                    s.duration_sec = int(value)
                else:
                    setattr(s, field, str(value))
                found = True
    if not found:
        raise KeyError(f"step 不存在: {step_id}")

    return store.write("script", script.model_dump(), generated_from=cur["generated_from"])


def approve_step(store: ArtifactStore, step_id: str) -> dict:
    """step 状态转移 draft → approved（当前指针内容写，不产生新版本）。

    对齐 Runtime-State 4.1：draft → approved 版本不变——status 转移不是
    内容创作变化，bump 版本会触发下游假失效；
    步骤级状态转移不改资产级 status（资产级确认是另一动作）。
    """
    cur = store.read("script")
    if not cur:
        raise RuntimeError("script 不存在")
    content = dict(cur["content"])
    for ch in content["chapters"]:
        for s in ch["steps"]:
            if s["id"] == step_id:
                s["status"] = "approved"
                v = store.update_content("script", content)
                return {"step_id": step_id, "status": "approved", "version": v}
    raise KeyError(f"step 不存在: {step_id}")
