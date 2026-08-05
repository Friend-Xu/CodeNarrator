"""explanation_provider — 接线 M8-02 Production Explanation（M8-03）。

对话的"为什么"类请求 → M8-02 确定性解释（无 LLM）。
"""

from __future__ import annotations

from src.modules.explanation import explain


def explanation_for(workspace_dir: str, subject: str) -> dict:
    return explain(workspace_dir, subject)
