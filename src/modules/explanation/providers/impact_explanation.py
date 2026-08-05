"""impact_explanation — 影响范围解释（M8-02，C-064）。

事实来源：M7-02 impact 报告快照（subject 在 affected 里的报告）
——引用报告说明影响范围，不产生新影响分析。
"""

from __future__ import annotations

from src.core.artifacts import ArtifactStore
from src.modules.explanation.models import EvidenceReference
from src.modules.production_intelligence.impact import list_impact_reports


def impact_causes(store: ArtifactStore, subject: str,
                  version: str) -> tuple[list[str], list[EvidenceReference]]:
    causes, evidence = [], []
    for r in list_impact_reports(str(store.root)):
        affected = {a["artifact"] for a in r.get("affected", [])}
        if subject not in affected:
            continue
        cause = f"impact {r['report_id']}: {subject} 受影响"
        causes.append(cause)
        evidence.append(EvidenceReference(
            source="impact_report", ref=r["report_id"],
            detail=f"{subject} {version} 在影响报告中受影响"
                   f"（source {r['source']['artifact']} {r['source']['version']}）"))
    return causes, evidence
