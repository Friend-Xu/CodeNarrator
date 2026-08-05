"""AgentRequest — 意图解析后的结构化请求（M8-03，C-065 ②）。

User Message → Intent Interpretation → AgentRequest（结构化）→
Governance Router。v0.1 由确定性 parser 产生（接口可替换 LLM——
C-066 实现边界：LLM → 语言理解层 → AgentRequest → Governance
Router，不是 LLM → Runtime）。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

REQUEST_TYPES = ("explanation", "summary", "context_view",
                 "action_request", "modification_request")


class AgentRequest(BaseModel):
    """结构化请求（解释/摘要/上下文视图/动作请求/修改请求——动作与修改
    只进治理链；修改请求只分类不定位，C-083）。"""

    model_config = ConfigDict(extra="forbid")

    request_type: Literal["explanation", "summary", "context_view",
                          "action_request", "modification_request"]
    subject: str = ""
    raw: str = Field(min_length=1)
