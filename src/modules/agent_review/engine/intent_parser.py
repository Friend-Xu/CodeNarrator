"""Intent Parser（M8-03，C-065 ②）— User Message → 结构化 AgentRequest。

v0.1 确定性规则解析（接口可替换 LLM——语言理解层位置冻结）：
- "为什么/原因/解释/为何" → explanation（subject 从消息提取）
- "重新生成/重新渲染/修复/执行/生成" → action_request（动作候选，
  不执行）
- "状态/当前/概览/情况" → context_view
- 其他 → summary

subject 提取：消息中出现 final/final_artifact/render/timeline/audio
等关键词 → 对应 artifact；无 → 空（engine 决定默认 subject）。
"""

from __future__ import annotations

import re

from src.modules.agent_review.models import AgentRequest

_SUBJECT_KEYWORDS = {
    "final": "final_artifact", "出片": "final_artifact",
    "最终": "final_artifact", "视频": "final_artifact",
    "render": "render_execution", "渲染": "render_execution",
    "timeline": "timeline", "时间线": "timeline",
    "audio": "audio_manifest", "配音": "audio_manifest",
}

_EXPLAIN_HINTS = ("为什么", "为何", "原因", "解释", "怎么回", "为什么")
_ACTION_HINTS = ("重新生成", "重新渲染", "修复", "执行", "生成一下",
                 "重做", "跑一下")
_VIEW_HINTS = ("状态", "当前", "概览", "情况", "看看", "什么情况")


def parse_intent(message: str) -> AgentRequest:
    """确定性意图解析（v0.1 无 LLM；相同消息 → 相同 AgentRequest）。"""
    raw = message.strip()
    subject = ""
    for kw, aid in _SUBJECT_KEYWORDS.items():
        if kw in raw:
            subject = aid
            break
    if any(h in raw for h in _EXPLAIN_HINTS):
        rtype = "explanation"
    elif any(h in raw for h in _ACTION_HINTS):
        rtype = "action_request"
    elif any(h in raw for h in _VIEW_HINTS):
        rtype = "context_view"
    else:
        rtype = "summary"
    return AgentRequest(request_type=rtype, subject=subject, raw=raw)
