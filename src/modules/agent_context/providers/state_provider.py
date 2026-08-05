"""state_provider — production_state 引用（M8-01，C-062 ③：只引用不复制）。

引用 M7-01 的 production_state 投影缓存（runtime/production_state.json，
Derived Cache）；version 常量 "001"——缓存无版本演化，常量标识
缓存代次。
"""

from __future__ import annotations

from src.modules.agent_context.models import ContextSourceRef


def production_state_ref(workspace_dir: str) -> ContextSourceRef:
    return ContextSourceRef(artifact="production_state", version="001")
