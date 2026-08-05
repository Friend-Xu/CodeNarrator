"""Production State Projector（M7-01，A-030/C-057）— 状态投影，不产生状态。

- 只消费 ArtifactStore 事实：all_artifacts / read / stale_edges
  （C-057 ④：唯一事实来源 = Artifact Graph，不重新计算）
- 状态判定：
  current  = doc 存在且无 stale_edges
  stale    = doc 存在且有 stale_edges（stale_reason 直接映射第一条边）
  missing  = 标准生产链产物（audio_manifest/timeline/render_execution/
             final_artifact）文件不存在
  unknown  = 文件存在但无法读取（JSON 损坏）
- 投影不注册 ArtifactStore（C-057 ⑤）：写 runtime/production_state.json
  为 Derived Cache（git status 类比，可删重建——F2：删除不影响
  Artifact Graph）
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from src.core.artifacts import ArtifactStore
from src.modules.production_intelligence.models.production_state import (
    ArtifactState,
    ProductionStateReport,
    StaleReason,
)

# 标准生产链产物（M4：audio → timeline → render → final）
CHAIN_ARTIFACTS = ("audio_manifest", "timeline", "render_execution",
                   "final_artifact")


def project_state(workspace_dir: str) -> dict:
    """Artifact Graph → ProductionStateReport（只读投影，零副作用）。"""
    store = ArtifactStore(workspace_dir)
    present = set(store.all_artifacts())
    artifacts: list[ArtifactState] = []

    for aid in sorted(present | set(CHAIN_ARTIFACTS)):
        if aid not in present:
            artifacts.append(ArtifactState(
                type=aid, ref=aid, version="", state="missing"))
            continue
        doc = store.read(aid)
        if doc is None:
            # 文件存在但无法读取（JSON 损坏）——状态无法确定
            artifacts.append(ArtifactState(
                type=aid, ref=aid, version="", state="unknown"))
            continue
        edges = store.stale_edges(aid)
        if edges:
            e = edges[0]
            artifacts.append(ArtifactState(
                type=aid, ref=aid, version=f"v{doc['version']}",
                state="stale",
                stale_reason=StaleReason(source=e["artifact"],
                                         source_version=f"v{e['version']}")))
        else:
            artifacts.append(ArtifactState(
                type=aid, ref=aid, version=f"v{doc['version']}",
                state="current"))

    report = ProductionStateReport(
        projection_version="0.1",
        workspace=store.root.name,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        artifacts=artifacts,
    )
    # Derived Cache（可删重建；非 Source of Truth，C-057 ⑤）
    runtime_dir = store.root / "runtime"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    (runtime_dir / "production_state.json").write_text(
        json.dumps(report.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8")
    return report.model_dump()


def read_state(workspace_dir: str) -> dict | None:
    """缓存投影只读（无缓存 → None，重新 project_state 可重建）。"""
    p = ArtifactStore(workspace_dir).root / "runtime" / "production_state.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
