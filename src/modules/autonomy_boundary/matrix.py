"""Human Boundary Matrix 服务（M10-02，A-039/C-071）— 权限事实查询。

- boundary_matrix：冻结矩阵投影（4 动作 × 4 档）
- ai_allowed：动作 × 档位 → AI 是否允许（档位序 read < advise <
  create_proposal < execute；allowed = 该档及以下全开）
- v0.1 不变式：没有任何动作 execute 档开放（F1）——矩阵是权限
  事实不是建议
"""

from __future__ import annotations

from src.modules.autonomy_boundary.models import (
    BOUNDARY_MATRIX,
    BoundaryAction,
)

_LEVELS = ("read", "advise", "create_proposal", "execute")


def boundary_matrix() -> list[dict]:
    """冻结矩阵投影（只读）。"""
    return [a.model_dump() for a in BOUNDARY_MATRIX]


def _entry(action: str) -> BoundaryAction:
    for a in BOUNDARY_MATRIX:
        if a.action == action:
            return a
    raise ValueError(f"动作不在矩阵: {action}")


def ai_allowed(action: str, level: str) -> bool:
    """AI 在该动作上的档位是否开放（级联：高阶开放隐含低阶开放）。"""
    if level not in _LEVELS:
        raise ValueError(f"未知权限档: {level}")
    a = _entry(action)
    idx = _LEVELS.index(level)
    return all(getattr(a, _LEVELS[i]) for i in range(idx + 1))


def ai_max_level(action: str) -> str:
    """AI 最高允许档（read/advise/create_proposal——v0.1 无 execute）。"""
    a = _entry(action)
    highest = "read"
    for level in _LEVELS[1:]:
        if getattr(a, level):
            highest = level
    return highest
