"""impact_provider — Impact Report 快照引用（M8-01，C-062 ③）。"""

from __future__ import annotations

from src.modules.production_intelligence.impact import list_impact_reports


def reports_ref(workspace_dir: str) -> list[str]:
    return [r["report_id"] for r in list_impact_reports(workspace_dir)]
