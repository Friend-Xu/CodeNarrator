"""Production Conversational Review（M8-03，A-037/C-065~067）— 受治理
生产审查的对话接口。

Human → natural language → Production Assistant → read（Governed
Context）→ explain / summarize / prepare → Human Decision → existing
governance（Proposal / Approval / Runtime）。AI 只能推动治理链，
不能替代治理链（Conversation 是 Interface 非 Authority）。
"""

from src.modules.agent_review.engine import parse_intent, review
from src.modules.agent_review.models import (
    REQUEST_TYPES,
    RESPONSE_TYPES,
    RESPONSE_VERSION,
    AgentRequest,
    AgentResponse,
    RelatedRef,
)

__all__ = ["review", "parse_intent", "RESPONSE_VERSION", "RESPONSE_TYPES",
           "AgentResponse", "RelatedRef", "REQUEST_TYPES", "AgentRequest"]
