"""Production Autonomy Boundary（M10，A-039/C-071~073）— AI 最大自主权
边界定义（非 Automation）。

C-071 Automation≠Autonomy：自动执行不等于拥有生产权——AI 可
发现 stale/生成 Impact/生成 Plan/请求 Approval，不可决定影响/
修改 Artifact/发布。
C-072 Capability Requires Permission Model：registry 扩展 mode/actor，
v0.1 全 approval_required + [user]。
C-073 Simulation Before Production：Agent → Simulation → Diff →
Human Approval（M7-04）→ Production Runtime。
"""

from src.modules.autonomy_boundary.matrix import (
    ai_allowed,
    ai_max_level,
    boundary_matrix,
)
from src.modules.autonomy_boundary.models import (
    AUTONOMY_REGISTRY,
    BOUNDARY_MATRIX,
    AutomationCapability,
    BoundaryAction,
    SimulationDiff,
    SimulationRequest,
    SimulationResult,
)
from src.modules.autonomy_boundary.registry import (
    check_permission,
    list_capabilities,
)
from src.modules.autonomy_boundary.simulation import (
    list_simulations,
    simulate,
)

__all__ = ["list_capabilities", "check_permission", "boundary_matrix",
           "ai_allowed", "ai_max_level", "simulate", "list_simulations",
           "AutomationCapability", "AUTONOMY_REGISTRY", "BoundaryAction",
           "BOUNDARY_MATRIX", "SimulationRequest", "SimulationResult",
           "SimulationDiff"]
