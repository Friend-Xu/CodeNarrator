"""Agent Context API（M8-01，C-062）— 只读投影 + build 动作薄壳。

允许 GET /api/agent/context + POST /api/agent/context/build；
禁止 apply / update（F4——Context 无行动端点，防演化成隐藏
Runtime API）。
"""

from __future__ import annotations

import asyncio

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/api/agent")


@router.get("/context")
def agent_context():
    """已 build 的 AgentContext 缓存（只读；无 → None）。"""
    from src.modules.agent_context import read_context
    from src.ui.script_api import DEFAULT_WS_DIR
    return read_context(DEFAULT_WS_DIR) or {"exists": False}


@router.post("/context/build")
async def agent_context_build():
    """M8-01：确定性 Context Builder（无 LLM）→ AgentContext 投影。

    只读聚合（F1 hash invariant）；写 runtime/agent_context.json 为
    Derived Cache（F2 可删重建；F3 旧 Context 不自动变化）。
    """
    from src.modules.agent_context import build_context
    from src.ui.script_api import DEFAULT_WS_DIR
    try:
        return await asyncio.to_thread(build_context, DEFAULT_WS_DIR)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)
