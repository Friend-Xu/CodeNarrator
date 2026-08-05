"""Agent Context Layer（M8-01，A-035/C-062~063）— Agent 可消费的
治理世界视图。

Context = 当前事实快照（Projection 非 Memory）；Agent 只消费
（ArtifactStore = Truth，C-061 ④）；Agent 动作经治理接口
（AgentActionProposal → human review → Governance Proposal →
Runtime，C-063）。
"""

from src.modules.agent_context.builder import build_context, read_context
from src.modules.agent_context.models import (
    AGENT_PROPOSAL_VERSION,
    CONTEXT_VERSION,
    AgentActionProposal,
    AgentContext,
    CapabilitiesRef,
    ContextProject,
    ContextSourceRef,
    DecisionLogRef,
    ImpactRef,
    PlansRef,
    SignalsRef,
)
from src.modules.agent_context.providers import (
    plans_ref,
    production_state_ref,
    related_capabilities,
    reports_ref,
    signals_ref,
)

__all__ = ["build_context", "read_context", "CONTEXT_VERSION",
           "AgentContext", "ContextProject", "ContextSourceRef",
           "SignalsRef", "ImpactRef", "PlansRef", "CapabilitiesRef",
           "DecisionLogRef", "AGENT_PROPOSAL_VERSION",
           "AgentActionProposal", "production_state_ref", "signals_ref",
           "reports_ref", "plans_ref", "related_capabilities"]
