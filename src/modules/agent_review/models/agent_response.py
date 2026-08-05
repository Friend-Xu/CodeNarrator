"""AgentResponse v0.1 — 受治理生产审查的对话响应（M8-03，A-037/C-066）。

C-066 冻结语义：
- type Literal["explanation", "summary", "context_view",
  "action_request", "modification_request"]——结构化响应，非自由文本
- 结构性禁止 execute/apply/patch/approved/artifact_update/
  runtime_command（F4——Agent 输出不能携带执行/修改语义）
- context_ref 锚定输入 Context（F2——Response 全部引用 Context）
- action_request 只给治理入口（[Open Regeneration Approval] →
  M7-04），不执行（F5）
- modification_request（C-083）只给修改闭环入口
  （[Open Modification Proposal] → Change Proposal → Approval），
  不产修改、不落盘（AI 只产候选，落盘需人工确认）
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RESPONSE_VERSION = "0.1"

RESPONSE_TYPES = ("explanation", "summary", "context_view",
                  "action_request", "modification_request")


class RelatedRef(BaseModel):
    """Response 引用的事实（source + ref——必须指向已存在归档；
    detail 承载句子级追溯详情，F2）。"""

    model_config = ConfigDict(extra="forbid")

    source: str = Field(min_length=1)
    ref: str = Field(min_length=1)
    detail: str = ""


class AgentResponse(BaseModel):
    """对话响应（只推动治理链，不替代治理链）。"""

    model_config = ConfigDict(extra="forbid")

    response_version: Literal["0.1"] = RESPONSE_VERSION
    type: Literal["explanation", "summary", "context_view",
                  "action_request", "modification_request"]
    context_ref: dict = Field(default_factory=dict)
    content: str = Field(min_length=1)
    related_refs: list[RelatedRef] = Field(default_factory=list)
