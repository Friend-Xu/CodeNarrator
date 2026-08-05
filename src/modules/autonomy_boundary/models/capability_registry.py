"""AutomationCapability — M10-01 Capability Registry 权限模型（A-039/C-072）。

C-072 冻结：Capability 必须带权限模型。action 单源派生 M7-03
CAPABILITY_REGISTRY（禁两套 registry 分裂）；mode/actor 是本层声明。

v0.1 数据冻结：全部 capability = approval_required + actor [user]——
没有任何 automatic 条目（自动执行未获批；schema 预留 future 档）。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CAPABILITY_MODES = ("approval_required", "automatic")
CAPABILITY_ACTORS = ("user", "agent")


class AutomationCapability(BaseModel):
    """单个生产能力的权限声明（extra="forbid"——无 mode/actor 拒绝）。"""

    model_config = ConfigDict(extra="forbid")

    capability: str = Field(min_length=1)
    action: str = Field(min_length=1)
    mode: Literal["approval_required", "automatic"]
    actor: list[Literal["user", "agent"]] = Field(min_length=1)


def build_autonomy_registry() -> list[AutomationCapability]:
    """从 M7-03 动作映射派生权限视图（动作单源，权限本层声明）。"""
    from src.modules.production_intelligence.planner import (
        CAPABILITY_REGISTRY,
    )
    return [
        AutomationCapability(capability=cap, action=CAPABILITY_REGISTRY[cap],
                             mode="approval_required", actor=["user"])
        for cap in sorted(CAPABILITY_REGISTRY)
    ]


AUTONOMY_REGISTRY = build_autonomy_registry()
