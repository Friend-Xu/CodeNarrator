"""大纲提案（Core Service）：3 版 LLM 候选 + 节拍硬验证 + 模板降级。

对齐 UserWorkflow 3.3 / 方案书 M2：
- LLM 基于（审阅后）知识事实生成 3 版（由浅入深/按场景/按痛点 = 3 种叙事节奏）
- 节拍层约束（可验证，非内容约束）：开场钩子 + 反直觉点 + 每章事实引用 + 时长守恒；
  表达层自由（标题/例子/角度）——防机械重复（2026-08-04 对齐裁决）
- 每章带 fact_refs（溯源：依据的知识事实编号，防编造链）
- 失败重试（反馈注入，约束层级 3）→ 仍失败 → 确定性模板降级（payload.fallback=True）
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor

from src.core.artifacts import ArtifactStore
from src.core.models import Outline, OutlineChapter
from src.utils.json_parser import extract_json

STRATEGIES = [
    ("由浅入深", "按概念复杂度递进，先基础后进阶"),
    ("按场景", "按真实使用场景组织章节，贴近任务"),
    ("按痛点", "按常见问题/痛点组织，先解决问题再补概念"),
]

_LLM_TIMEOUT = 30  # LLM 端点慢/挂时最多等 30s，超时走降级（防 GUI 静默挂死）


def propose_outlines(store: ArtifactStore, llm=None, target_sec: int = 300,
                     strategy: str | None = None) -> list[dict]:
    """知识 → Creation Proposal（P3 Step 2：候选实体化为 Proposal）。

    strategy=None → 3 版全出（旧语义，兼容）；strategy 指定（STRATEGIES 之一）
    → 只生成对应 1 版（GUI 选版式后按需生成，2026-08-04 裁决）。
    会话态承载（ProposalService.create），不落资产；选中 = accept Creation
    Proposal（accept_outline_proposal → apply_outline）。payload = 审批载体
    （C-022），不叫 candidate。
    """
    knowledge = store.read("knowledge")
    if not knowledge:
        raise RuntimeError("knowledge 不存在，先 collect")
    content = knowledge["content"]
    excluded = set(content.get("excluded_ids", []))
    facts = [f for f in content.get("facts", []) if f.get("id") not in excluded]

    selected = STRATEGIES if strategy is None else [next(
        (s for s in STRATEGIES if s[0] == strategy), None)]
    if selected is None or selected[0] is None:
        raise ValueError(f"未知大纲版式: {strategy!r}，必须是 {[s[0] for s in STRATEGIES]}")

    proposals = []
    for idx, (name, note) in enumerate(selected):
        payload = _generate_with_llm(llm, content, facts, name, note, target_sec, idx)
        fallback = payload is None
        if fallback:
            payload = _fallback_payload(content, name, note, target_sec, idx)
        proposals.append({
            "proposal_id": f"cr_outline_{idx:03d}",
            "type": "creation",
            "target": {"artifact_id": "outline"},
            "change_summary": f"大纲提案：{name}",
            "impact_set": ["script"],
            "payload": {**payload, "fallback": fallback},
        })
    return proposals


def _generate_with_llm(llm, content: dict, facts: list[dict], strategy: str,
                       note: str, target_sec: int, idx: int) -> dict | None:
    """LLM 生成 + 节拍硬验证 + 重试反馈（约束层级 3）；失败/无 LLM → None（走降级）。"""
    if llm is None or not facts:
        return None
    title = content.get("title", "未命名")
    fact_lines = "\n".join(
        f"[{f['id']}] {f['statement']}（出处：{f.get('source_ref', '')}）" for f in facts)
    sys_prompt = (
        "你是技术讲解大纲设计师。基于给定的知识事实生成一版视频大纲。\n"
        "只输出 JSON，不要任何其他文字。格式：\n"
        '{"hook": "开场钩子（一句话，前 15 秒抓住观众，不寒暄不自我介绍）",\n'
        ' "contrarian": "全片一个反直觉点（一句话，挑战常规认知）",\n'
        ' "chapters": [{"title": "章节标题", "purpose": "本章观众将获得什么",\n'
        '   "duration_sec": 秒数, "fact_refs": ["事实编号"]}]}\n'
        "要求：\n"
        "- 章节 2~5 章；每章必须引用至少 1 个给定事实编号\n"
        "- 只能引用给定事实编号，不得虚构\n"
        "- 各章 duration_sec 之和必须等于目标总时长\n"
        "- 章与章之间的角度/结构要有变化，不要同构重复")
    user = (f"主题：《{title}》\n叙事策略：{strategy}——{note}\n"
            f"目标总时长：{target_sec} 秒\n\n知识事实：\n{fact_lines}")

    feedback = "未知错误"
    for attempt in range(2):
        try:
            def _call():
                # max_tokens=2500：hook+反直觉点+2~5 章 JSON 典型 500~900，
                # 余量给长章节标题与推理型模型（预算含推理过程，2026-08-04 校准）
                return llm.chat(messages=[{"role": "user", "content": user}],
                                system=sys_prompt, max_tokens=2500)

            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(_call)
                resp = future.result(timeout=_LLM_TIMEOUT)
            data = json.loads(extract_json(resp))
            errors = _validate_beat(data, facts, target_sec)
            if not errors:
                chapters = [{"id": f"ch_{idx + 1}{i:02d}",
                             **{k: c[k] for k in ("title", "purpose", "duration_sec", "fact_refs")
                                if k in c}}
                            for i, c in enumerate(data["chapters"])]
                return {
                    "version_label": f"方案 {chr(65 + idx)}",
                    "strategy": strategy, "note": note,
                    "hook": str(data["hook"]).strip(), "contrarian": str(data["contrarian"]).strip(),
                    "outline": Outline(title=title, total_duration_sec=target_sec,
                                       hook=str(data["hook"]).strip(),
                                       contrarian=str(data["contrarian"]).strip(),
                                       chapters=[OutlineChapter(**c) for c in chapters]).model_dump(),
                }
            feedback = "；".join(errors)
        except Exception as e:
            feedback = f"{type(e).__name__}: {str(e)[:100]}"
        user = user + (f"\n\n上次校验反馈（第 {attempt + 1} 次）：{feedback}"
                       "——修正后重新输出完整 JSON。")
    print(f"[outline] LLM 大纲生成失败（重试 2 次），走模板降级: {feedback}", file=sys.stderr)
    return None


def _validate_beat(data, facts: list[dict], target_sec: int) -> list[str]:
    """节拍层硬验证（确定性）：hook/反直觉点必填、事实引用必达且真实、时长守恒。"""
    errors = []
    if not isinstance(data, dict):
        return ["输出不是 JSON 对象"]
    if not str(data.get("hook", "")).strip():
        errors.append("hook 缺失（开场钩子必填）")
    if not str(data.get("contrarian", "")).strip():
        errors.append("contrarian 缺失（反直觉点必填）")
    chapters = data.get("chapters")
    if not isinstance(chapters, list) or not 2 <= len(chapters) <= 5:
        errors.append(f"chapters 需 2~5 章，实际 {len(chapters) if isinstance(chapters, list) else '非数组'}")
        return errors
    fact_ids = {f["id"] for f in facts}
    total = 0
    for i, c in enumerate(chapters):
        if not isinstance(c, dict):
            errors.append(f"章节 {i + 1} 不是对象")
            continue
        if not str(c.get("title", "")).strip():
            errors.append(f"章节 {i + 1} title 缺失")
        if not str(c.get("purpose", "")).strip():
            errors.append(f"章节 {i + 1} purpose 缺失")
        d = c.get("duration_sec")
        if not isinstance(d, int) or not 1 <= d <= 3600:
            errors.append(f"章节 {i + 1} duration_sec 非法（需 1~3600 整数）")
        else:
            total += d
        refs = c.get("fact_refs")
        if not isinstance(refs, list) or not refs:
            errors.append(f"章节 {i + 1} 未引用事实（fact_refs 必填）")
        elif not all(r in fact_ids for r in refs):
            errors.append(f"章节 {i + 1} 引用了未知事实编号: {refs}")
    if total != target_sec:
        errors.append(f"时长不守恒：各章之和 {total} ≠ 目标 {target_sec}")
    return errors


def _fallback_payload(content: dict, strategy: str, note: str,
                      target_sec: int, idx: int) -> dict:
    """确定性模板（约束层级 5）：LLM 不可用/失败时的降级产物，payload.fallback=True 标注。"""
    chapters = _build_chapters(content, strategy, note, target_sec, idx + 1)
    return {"version_label": f"方案 {chr(65 + idx)}", "strategy": strategy, "note": note,
            "outline": Outline(title=content.get("title", "未命名"),
                               total_duration_sec=target_sec, chapters=chapters).model_dump()}


def _build_chapters(knowledge: dict, strategy: str, note: str, target_sec: int, idx: int) -> list[OutlineChapter]:
    """确定性章节骨架（降级用）：保证 3 版结构可区分、时长守恒。"""
    title = knowledge.get("title", "未命名")
    if strategy == "按场景":
        names = [f"{title}：场景一", f"{title}：场景二", f"{title}：收束"]
        purps = ["上手即用", "进阶用法", "回顾与行动指引"]
    elif strategy == "按痛点":
        names = [f"{title}：常见坑", f"{title}：避坑指南", f"{title}：收束"]
        purps = ["先解决最痛的", "系统补概念", "回顾与行动指引"]
    else:
        names = [f"{title}：基础概念", f"{title}：核心用法", f"{title}：收束"]
        purps = ["建立认知", "掌握核心", "回顾与行动指引"]

    n = 3
    per = target_sec // n
    return [OutlineChapter(id=f"ch_0{idx}{i}", title=names[i], purpose=purps[i],
                           duration_sec=per if i < n - 1 else target_sec - per * (n - 1))
            for i in range(n)]


def apply_outline(store: ArtifactStore, payload: dict) -> int:
    """Accept Creation Proposal 的副作用：outline 资产创建（知识 → outline v1）。

    阶段边界保持：accept outline ≠ generate script（Approval 不是 Pipeline Trigger）。
    """
    return store.write("outline", payload["outline"],
                       generated_from=[{"artifact": "knowledge",
                                        "version": store.current_version("knowledge")}])
