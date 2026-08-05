"""Automation Capability Registry 服务（M10-01，A-039/C-072）— 权限视图。

- list_capabilities：全部能力权限声明投影（只读）
- check_permission：capability × actor → 是否允许该执行者驱动
  （v0.1：actor 必须在声明列表 + mode=approval_required → 经治理执行）
- 动作单源 M7-03（build_autonomy_registry 派生）；本层只加权限模型
"""

from __future__ import annotations

from src.modules.autonomy_boundary.models import (
    AUTONOMY_REGISTRY,
    AutomationCapability,
)


def list_capabilities() -> list[dict]:
    """Capability 权限声明投影（只读，不含任何执行语义）。"""
    return [c.model_dump() for c in AUTONOMY_REGISTRY]


def _entry(capability: str) -> AutomationCapability:
    for c in AUTONOMY_REGISTRY:
        if c.capability == capability:
            return c
    raise ValueError(f"capability 不在 registry: {capability}")


def check_permission(capability: str, actor: str) -> dict:
    """actor 是否允许驱动该 capability（v0.1：仅 user + 需批准）。"""
    c = _entry(capability)
    allowed = actor in c.actor and c.mode == "approval_required"
    return {"capability": c.capability, "action": c.action,
            "mode": c.mode, "actor": actor, "allowed": allowed}
