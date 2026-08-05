"""Production Intelligence（M7，A-029/C-056~057）— 生产智能层。

M7 不改变生产事实，只投影生产事实，让人和 AI 理解当前状态、
影响范围和下一步行动（C-056-1 projection-only；C-056-2 不拥有
Artifact 状态——ArtifactStore 是唯一事实源）。
"""

from src.modules.production_intelligence.models.production_state import (
    PROJECTION_VERSION,
    STATE_VALUES,
    ArtifactState,
    ProductionStateReport,
    StaleReason,
)
from src.modules.production_intelligence.state import (
    project_state,
    read_state,
)

__all__ = ["project_state", "read_state", "PROJECTION_VERSION",
           "STATE_VALUES", "ProductionStateReport", "ArtifactState",
           "StaleReason"]
