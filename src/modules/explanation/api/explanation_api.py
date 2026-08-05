"""Explanation API（M8-02，C-064）— 即时解释投影（不落盘、不缓存）。

POST /api/agent/explain {subject} → Explanation（确定性模板）；
无 action/recommendation 端点（F4/F6——Explanation 只解释）。
"""

from __future__ import annotations

import asyncio

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/api/agent")


@router.post("/explain")
async def agent_explain(body: dict):
    """M8-02：subject artifact → 生产事实解释（只解释，不行动）。

    F1 hash invariant；F3 即时生成（Context 变化 → Explanation
    变化，不缓存自己的事实）。
    """
    from src.modules.explanation import explain
    from src.ui.script_api import DEFAULT_WS_DIR
    try:
        subject = str(body.get("subject", ""))
        return await asyncio.to_thread(explain, DEFAULT_WS_DIR, subject)
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)
