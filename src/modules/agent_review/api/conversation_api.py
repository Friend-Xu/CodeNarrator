"""Conversation API（M8-03，A-037/C-065~067）— 无状态对话接口。

POST /api/agent/conversation {message} → AgentResponse：
- 无状态（F3：Chat history 不成为 Truth）
- 不落盘（F6/F7：无会话文件、无隐藏 memory）
- 只读（F1）；action_request 只给治理入口不执行（F5）
"""

from __future__ import annotations

import asyncio

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/api/agent")


@router.post("/conversation")
async def agent_conversation(body: dict):
    """User Message → AgentResponse（结构化；v0.1 确定性意图解析）。"""
    from src.modules.agent_review import review
    from src.ui.script_api import DEFAULT_WS_DIR
    try:
        message = str(body.get("message", ""))
        if not message.strip():
            return JSONResponse({"ok": False, "error": "消息为空"},
                                status_code=400)
        return await asyncio.to_thread(review, DEFAULT_WS_DIR, message)
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)
