"""plan_explanation — 恢复计划解释（M8-02，C-064）。

事实来源：M7-03 plan 快照（subject 在 steps.target 里的计划）——
引用计划说明存在恢复路径，不执行、不推荐（Explanation ≠
Recommendation，C-064 ③）。
"""

from __future__ import annotations

from src.core.artifacts import ArtifactStore
from src.modules.explanation.models import EvidenceReference
from src.modules.production_intelligence.planner import list_plans


def plan_causes(store: ArtifactStore, subject: str,
                version: str) -> tuple[list[str], list[EvidenceReference]]:
    causes, evidence = [], []
    for p in list_plans(str(store.root)):
        targets = {s["target"] for s in p.get("steps", [])}
        if subject not in targets:
            continue
        cause = f"plan {p['plan_id']}: {subject} 在恢复计划中"
        causes.append(cause)
        evidence.append(EvidenceReference(
            source="regeneration_plan", ref=p["plan_id"],
            detail=f"{subject} {version} 在计划 {p['plan_id']} 的恢复步骤中"))
    return causes, evidence
