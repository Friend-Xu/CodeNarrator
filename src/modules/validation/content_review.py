"""内容审查 gate — 设备声明质检（LLM 审查，纯函数）。

对标 video_explainer 的 refine phase 与 LASEV 的质量门禁：
生成 → LLM 审查（数据真实性/标题/单调/匹配）→ 不合格步骤重生成 → 复检。
本模块只做审查；重生成逻辑在 content_enricher 中（避免循环依赖）。
"""

import json

from src.utils.prompt_loader import load_prompt
from src.utils.json_parser import parse_json

REVIEW_PROMPT = load_prompt("content_review.md")


def review_chapter(ctx: dict, steps: list, provider, max_tokens=4096) -> list:
    """审查单章设备声明。

    Args:
        ctx: enricher 构建的章节上下文（含 title/pool_str/steps）
        steps: 该章的 enriched steps（含 device/data）

    Returns:
        [{step_id, reason}, ...]，LLM 失败时返回 []（不阻塞流程）。
    """
    if not steps:
        return []

    nar_by_id = {s["step_id"]: s.get("narration", "") for s in ctx["steps"]}
    blocks = []
    for s in steps:
        blocks.append(
            f"--- {s['step_id']} [{s.get('device', '?')}] ---\n"
            f"data: {json.dumps(s.get('data', {}), ensure_ascii=False)}\n"
            f"旁白: {nar_by_id.get(s['step_id'], '')}"
        )
    user = (
        f"章节: {ctx['title']} ({ctx['chapter_id']})\n\n"
        f"Info Pool（真实数据来源）:\n{ctx['pool_str']}\n\n"
        f"全部步骤:\n" + "\n".join(blocks)
    )
    try:
        resp = provider.chat(
            messages=[{"role": "user", "content": user}],
            system=REVIEW_PROMPT,
            max_tokens=max_tokens,
        )
        raw = parse_json(resp)
        issues = raw.get("issues", []) if isinstance(raw, dict) else raw
        return [
            i for i in issues
            if isinstance(i, dict) and i.get("step_id") and i.get("reason")
        ]
    except Exception:
        return []
