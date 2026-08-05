"""plan_provider — Regeneration Plan 快照引用（M8-01，C-062 ③）。"""

from __future__ import annotations

from src.modules.production_intelligence.planner import list_plans


def plans_ref(workspace_dir: str) -> list[str]:
    return [p["plan_id"] for p in list_plans(workspace_dir)]
