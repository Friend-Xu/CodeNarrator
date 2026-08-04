"""LLM 文本生成防御 helper — 复述指令拦截 + 多 prompt 重试 + fallback。

从 services/script.py._narration 抽取；生成型工具（口播初稿 / 修订候选）共用：
元思考/复述拦截（中英文 marker）、引号剥离、失败降级不中断。
"""

# 模型复述指令 / 元思考的防御 marker（中英文）
DEFENSE_MARKERS = (
    "用户要求", "我们需要理解", "技术讲解脚本作者", "直接输出", "示例输出",
    "The user wants", "I need to", "Directly output", "write the oral",
)

# 书面词黑名单（口播约束：禁书面词）
FORBIDDEN_WORDS = ("该", "需", "进行", "由于")


def rewrite_with_guard(llm, *, system: str, prompts: list[str], fallback: str,
                       max_tokens: int = 300, markers=DEFENSE_MARKERS) -> str:
    """逐 prompt 尝试 LLM 输出；命中防御 marker / 空响应 / 异常 → 下一个 prompt；全败 → fallback。

    max_tokens=300 与调用方 ≤60 字口播约束匹配；若调用方放宽字数约束，
    需同步上调（推理型模型预算含推理过程，2026-08-04 校准）。
    llm 为 None（无 API key / 模板确定性模式）→ 直接 fallback。
    """
    if llm is None:
        return fallback
    for p in prompts:
        try:
            resp = llm.chat(messages=[{"role": "user", "content": p}],
                            system=system, max_tokens=max_tokens)
            text = (resp or "").strip().strip("\"'")
            if not text or any(mark in text for mark in markers):
                continue
            return text
        except Exception:
            continue
    return fallback
