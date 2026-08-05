"""context_provider — 接线 M8-01 AgentContext / M7-01 State（M8-03）。

对话的"状态/概览"类请求 → 生产状态投影（只读引用）。
"""

from __future__ import annotations

from src.modules.production_intelligence import project_state


def state_projection(workspace_dir: str) -> dict:
    return project_state(workspace_dir)
