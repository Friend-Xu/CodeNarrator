"""脚本写作（Core Service）：初稿 + 步级字段级改写循环 — 对齐 UserWorkflow 4。

M1 改写 = 步级字段级修改（narration / visual_hint / duration_sec），走 Revision
Proposal 流（propose → apply）；全文重写为 M3（UserWorkflow 4.2 愿景标注）。

Feedback Impact（字段级映射优先）：改 narration → scene/audio/subtitle 失效；
改 duration → 只重排时间线；改 visual_hint → 只重渲染 scene。
"""

from src.core.artifacts import ArtifactStore
from src.core.models import Chapter, Script, ScriptStep, StepPurpose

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
    if llm is not None:
        prompts = [
            (f"直接输出章节《{title}》第 {i} 点的口播文案正文，"
             "不要复述要求，不要任何前言或解释。输出语言必须是中文。"
             "示例输出：『权限模式一共六种，按你的工作流选一种就行。』"),
            f"写一句中文口播：{title} 第 {i} 点。只输出这句话本身。",
        ]
        for p in prompts:
            try:
                resp = llm.chat(messages=[{"role": "user", "content": p}],
                                system=("你是技术讲解脚本作者。要求：口语化、不超过 60 字、"
                                        "禁书面词（该/需/进行/由于）。"),
                                max_tokens=300)
                text = resp.strip().strip("\"'")
                # 防御：模型复述指令/元思考（中英文）→ 换更短 prompt 重试
                if any(mark in text for mark in ("用户要求", "我们需要理解", "技术讲解脚本作者",
                                                 "直接输出", "示例输出",
                                                 "The user wants", "I need to", "Directly output",
                                                 "write the oral")):
                    continue
                if text:
                    return text
            except Exception:
                continue
    return f"这一点的关键是：{title} 的第 {i} 个要点，记住核心用法就够了。"


def impact_analysis(step_id: str, field: str) -> list[str]:
    """影响分析：字段级映射（改了 narration → scene/audio/subtitle 失效）。"""
    if field not in STEP_FIELDS:
        raise ValueError(f"M1 只支持字段级修改: {sorted(STEP_FIELDS)}")
    return FIELD_IMPACT[field]


def propose_revision(store: ArtifactStore, step_id: str, field: str, value) -> dict:
    """【propose 端】修订提案：影响分析 + 变更摘要，不落盘。"""
    impact = impact_analysis(step_id, field)
    return {
        "proposal_id": f"rev_{field}_{step_id}",  # 解析：rsplit("_", 2) → field, step_id
        "type": "revision",
        "target": step_id,
        "field": field,
        "change_summary": f"{field} 改写: {str(value)[:40]}",
        "impact_set": impact,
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
