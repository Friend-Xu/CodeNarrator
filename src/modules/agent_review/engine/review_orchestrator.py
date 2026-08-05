"""Review Orchestrator（M8-03，A-037/C-065~066）— 意图 → 治理路由。

AgentRequest → AgentResponse：
- explanation → M8-02 Production Explanation（直接回答"为什么"）
- context_view / summary → M8-01 AgentContext（状态摘要）
- action_request → 动作请求候选 + 治理入口提示（不执行——
  F5：Action 必须进入已有 Governance；[Open Regeneration
  Approval] → M7-04）

无状态（F3：Chat history 不成为 Truth）；不落盘（F6/F7：
无会话文件、无隐藏 memory）；只读（F1：hash invariant）。
"""

from __future__ import annotations

from src.core.artifacts import ArtifactStore
from src.modules.agent_review.models import AgentRequest, AgentResponse

DEFAULT_SUBJECT = "final_artifact"


def _explain_response(workspace_dir: str, subject: str) -> AgentResponse:
    from src.modules.agent_review.providers import explanation_for
    exp = explanation_for(workspace_dir, subject)
    return AgentResponse(
        response_version="0.1",
        type="explanation",
        context_ref=exp["source_context"],
        content=exp["narrative"],
        related_refs=[{"source": ev["source"], "ref": ev["ref"]}
                      for ev in exp["evidence"]],
    )


def _context_response(workspace_dir: str, summary: bool) -> AgentResponse:
    from src.modules.agent_review.providers import state_projection
    state = state_projection(workspace_dir)
    lines = [f"{a['type']} {a['state']} {a['version']}"
             for a in state["artifacts"]]
    content = ("当前生产状态：\n" + "\n".join(lines)) if summary else \
        ("当前生产状态摘要：" + "；".join(
            f"{a['type']}={a['state']}" for a in state["artifacts"]))
    return AgentResponse(
        response_version="0.1",
        type="summary" if summary else "context_view",
        context_ref={"artifact": "production_state", "version": "001"},
        content=content,
        related_refs=[{"source": "production_state",
                       "ref": a["type"]} for a in state["artifacts"]],
    )


def _action_response(workspace_dir: str, subject: str) -> AgentResponse:
    """动作请求候选：解释原因 + 治理入口提示，不执行（F5）。"""
    from src.modules.explanation import explain
    try:
        exp = explain(workspace_dir, subject)
        causes = "；".join(exp["cause"])
    except ValueError:
        causes = ""
    content = (f"检测到你希望重新生成 {subject}。\n"
               f"原因：{causes or '（无版本不一致或质量信号）'}。\n"
               f"下一步：创建 Regeneration Approval 请求？"
               f"（[Open Regeneration Approval] 进入 M7-04 治理链）")
    related = []
    if causes:
        related.append({"source": "regeneration_plan", "ref": "plan",
                        "detail": causes})
    return AgentResponse(
        response_version="0.1",
        type="action_request",
        context_ref={"artifact": "agent_context", "version": "001"},
        content=content,
        related_refs=related,
    )


def _modification_response(workspace_dir: str) -> AgentResponse:
    """修改意图入口提示（C-083）：只给闭环入口，不产修改、不落盘。

    [Open Modification Proposal] → Change Proposal（AI 只产候选）→
    Approval → 应用（Human Decision → Artifact Version）。
    related_refs 锚定当前生产状态资产（F2：引用必须指向已存在归档）。
    """
    from src.modules.agent_review.providers import state_projection
    try:
        state = state_projection(workspace_dir)
        refs = [{"source": "production_state", "ref": a["type"]}
                for a in state.get("artifacts", [])][:5]
    except Exception:
        refs = []
    return AgentResponse(
        response_version="0.1",
        type="modification_request",
        context_ref={"artifact": "agent_context", "version": "001"},
        content=("检测到修改意图。下一步：生成 Change Proposal？"
                 "（[Open Modification Proposal] 进入修改闭环——"
                 "AI 只产候选，落盘需人工确认）"),
        related_refs=refs,
    )


def review(workspace_dir: str, message: str) -> dict:
    """User Message → AgentResponse（无状态；不修改 Artifact/不执行）。"""
    from src.modules.agent_review.engine.intent_parser import parse_intent
    req = parse_intent(message)
    subject = req.subject or DEFAULT_SUBJECT
    if req.request_type == "explanation":
        resp = _explain_response(workspace_dir, subject)
    elif req.request_type in ("context_view", "summary"):
        resp = _context_response(workspace_dir, req.request_type == "summary")
    elif req.request_type == "modification_request":
        resp = _modification_response(workspace_dir)
    else:
        resp = _action_response(workspace_dir, subject)
    return resp.model_dump()
