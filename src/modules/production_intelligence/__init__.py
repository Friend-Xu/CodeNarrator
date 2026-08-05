"""Production Intelligence（M7，A-029/C-056~059）— 生产智能层。

M7 不改变生产事实，只投影生产事实，让人和 AI 理解当前状态、
影响范围和下一步行动（C-056-1 projection-only；C-056-2 不拥有
Artifact 状态——ArtifactStore 是唯一事实源）。
"""

from src.modules.production_intelligence.impact import (
    analyze_impact,
    list_impact_reports,
)
from src.modules.production_intelligence.models.impact_report import (
    IMPACT_REPORT_VERSION,
    IMPACT_VALUES,
    ImpactReport,
    ImpactSource,
    ImpactedArtifact,
    UnaffectedArtifact,
)
from src.modules.production_intelligence.models.production_state import (
    PROJECTION_VERSION,
    STATE_VALUES,
    ArtifactState,
    ProductionStateReport,
    StaleReason,
)
from src.modules.production_intelligence.models.regeneration_plan import (
    PLAN_STATUSES,
    PLAN_VERSION,
    PlanSource,
    PlanStep,
    RegenerationPlan,
)
from src.modules.production_intelligence.planner import (
    CAPABILITY_REGISTRY,
    UNKNOWN_CAPABILITY,
    generate_plan,
    list_plans,
)
from src.modules.production_intelligence.state import (
    project_state,
    read_state,
)

__all__ = ["project_state", "read_state", "analyze_impact",
           "list_impact_reports", "generate_plan", "list_plans",
           "CAPABILITY_REGISTRY", "UNKNOWN_CAPABILITY",
           "PROJECTION_VERSION", "STATE_VALUES", "ProductionStateReport",
           "ArtifactState", "StaleReason", "IMPACT_REPORT_VERSION",
           "IMPACT_VALUES", "ImpactReport", "ImpactSource",
           "ImpactedArtifact", "UnaffectedArtifact", "PLAN_VERSION",
           "PLAN_STATUSES", "RegenerationPlan", "PlanSource", "PlanStep"]
