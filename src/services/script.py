"""脚本写作（Core Service）：初稿 + 步级字段级改写循环 — 对齐 UserWorkflow 4。

M1 改写 = 步级字段级修改（narration / visual_hint / duration_sec），走 Revision
Proposal 流（propose → apply）；全文重写为 M3（UserWorkflow 4.2 愿景标注）。

Feedback Impact（字段级映射优先）：改 narration → scene/audio/subtitle 失效；
改 duration → 只重排时间线；改 visual_hint → 只重渲染 scene。
"""

from src.core.artifacts import ArtifactStore
from src.core.models import Chapter, Script, ScriptStep, StepPurpose
from src.utils.llm_text import rewrite_with_guard

STEP_FIELDS = {"narration", "visual_hint", "duration_sec"}

# 字段级影响映射（Feedback Impact，方案书 7.372）
FIELD_IMPACT = {
    "narration": ["scene", "audio", "subtitle"],
    "visual_hint": ["scene"],
    "duration_sec": ["timeline"],  # M1 无 timeline 资产，仅影响调度
}


def write_script(store: ArtifactStore, llm=None) -> int:
    """大纲 → 初稿（每步：narration + purpose + visual_hint + duration）。"""
    outline = store.read("outline")
    if not outline:
        raise RuntimeError("outline 不存在，先选择大纲")
    oc = outline["content"]

    # Step id 全片全局唯一（Step = 最小创作单元；修订按 id 定位，跨章不得同名）
    counter = iter(range(1, 10000))
    chapters = []
    for ch in oc["chapters"]:
        steps = [_build_step(ch, i + 1, llm, next(counter)) for i in range(3)]
        chapters.append(Chapter(id=ch["id"], title=ch["title"], purpose=ch["purpose"],
                                duration_sec=ch["duration_sec"], steps=steps))

    script = Script(title=oc["title"], chapters=chapters)
    return store.write("script", script.model_dump(),
                       generated_from=[{"artifact": "outline",
                                        "version": store.current_version("outline")}])


def _build_step(ch: dict, i: int, llm, global_no: int) -> ScriptStep:
    narration = _narration(ch["title"], i, llm)
    return ScriptStep(
        id=f"n_{global_no:03d}",
        purpose=StepPurpose(intent="explain", key_message=f"{ch['title']} 第 {i} 点"),
        narration=narration,
        duration_sec=8,
        visual_hint="概念卡片 + 关键行高亮",
    )


def _narration(title: str, i: int, llm) -> str:
    return rewrite_with_guard(
        llm,
        system=("你是技术讲解脚本作者。要求：口语化、不超过 60 字、"
                "禁书面词（该/需/进行/由于）。"),
        prompts=[
            (f"直接输出章节《{title}》第 {i} 点的口播文案正文，"
             "不要复述要求，不要任何前言或解释。输出语言必须是中文。"
             "示例输出：『权限模式一共六种，按你的工作流选一种就行。』"),
            f"写一句中文口播：{title} 第 {i} 点。只输出这句话本身。",
        ],
        fallback=f"这一点的关键是：{title} 的第 {i} 个要点，记住核心用法就够了。")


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
