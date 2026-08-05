"""capability_provider — 系统存在的能力（M8-01，C-062 ④）。

related ≠ available_actions：只说明系统有哪些能力（来自 M7-03
CAPABILITY_REGISTRY 的 artifact types），不是可调用动作——Agent
看到能力不等于可以调用（动作必须经治理接口）。
"""

from __future__ import annotations

from src.modules.production_intelligence.planner import CAPABILITY_REGISTRY


def related_capabilities() -> list[str]:
    return sorted(CAPABILITY_REGISTRY)
