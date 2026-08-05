"""Agent Context providers（M8-01）——每个 provider 独立只读消费一个
事实域（对齐 M6 Signal Provider 模式；Agent 只是消费者，C-061 ④）。"""

from src.modules.agent_context.providers.capability_provider import (
    related_capabilities,
)
from src.modules.agent_context.providers.impact_provider import reports_ref
from src.modules.agent_context.providers.plan_provider import plans_ref
from src.modules.agent_context.providers.quality_provider import signals_ref
from src.modules.agent_context.providers.state_provider import (
    production_state_ref,
)

__all__ = ["production_state_ref", "signals_ref", "reports_ref",
           "plans_ref", "related_capabilities"]
