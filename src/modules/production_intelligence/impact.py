"""Impact Analyzer（M7-02，A-031/C-058）— 影响范围投影，不决定生产动作。

- 唯一事实来源 = ArtifactStore 依赖边（C-058 ①）：direct =
  dependents(source) 一层（generated_from 含 source）；transitive =
  从 direct 继续 BFS 的更深层（无硬编码依赖判断）
- 不产生 Regeneration Plan（C-058 ⑤）——只回答"谁受影响"
- Impact Report 是快照（C-058 ⑦）：追加归档
  runtime/impact_reports/impact_<seq>.json（Derived Cache，可删
  重建；不注册 ArtifactStore——F1：生成 Impact 前后 artifact hash
  不变）
"""

from __future__ import annotations

import json

from src.core.artifacts import ArtifactStore
from src.modules.production_intelligence.models.impact_report import (
    IMPACT_REPORT_VERSION,
    ImpactReport,
    ImpactSource,
    ImpactedArtifact,
    UnaffectedArtifact,
)


def _reports_dir(store: ArtifactStore):
    d = store.root / "runtime" / "impact_reports"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _next_report_id(reports_dir) -> str:
    n = len(list(reports_dir.glob("impact_*.json")))
    return f"impact_{n + 1:03d}"


def _version_of(store: ArtifactStore, aid: str) -> str:
    doc = store.read(aid)
    return f"v{doc['version']}" if doc else ""


def analyze_impact(workspace_dir: str, source_artifact: str) -> dict:
    """source artifact 变化 → 受影响范围投影（direct + transitive）。"""
    store = ArtifactStore(workspace_dir)
    doc = store.read(source_artifact)
    if doc is None:
        raise ValueError(f"artifact 不存在: {source_artifact}")

    # direct = 直接 consumer（generated_from 含 source）
    direct = set(store.dependents(source_artifact))
    # transitive = direct 的下游（不含 source/direct 自身）
    transitive: set[str] = set()
    frontier, seen = list(direct), set(direct) | {source_artifact}
    while frontier:
        nxt = []
        for a in frontier:
            for dep in store.dependents(a):
                if dep not in seen:
                    seen.add(dep)
                    transitive.add(dep)
                    nxt.append(dep)
        frontier = nxt

    affected = ([ImpactedArtifact(artifact=a, version=_version_of(store, a),
                                  impact="direct")
                 for a in sorted(direct)] +
                [ImpactedArtifact(artifact=a, version=_version_of(store, a),
                                  impact="transitive")
                 for a in sorted(transitive)])
    affected_ids = set(direct) | transitive
    unaffected = [UnaffectedArtifact(artifact=a, version=_version_of(store, a))
                  for a in store.all_artifacts()
                  if a not in affected_ids and a != source_artifact]

    report = ImpactReport(
        impact_report_version=IMPACT_REPORT_VERSION,
        source=ImpactSource(artifact=source_artifact,
                            version=_version_of(store, source_artifact)),
        affected=affected,
        unaffected=unaffected,
    )
    out_dir = _reports_dir(store)
    rid = _next_report_id(out_dir)
    (out_dir / f"{rid}.json").write_text(
        json.dumps(report.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8")
    return report.model_dump() | {"report_id": rid}


def list_impact_reports(workspace_dir: str) -> list[dict]:
    """已归档 Impact 快照只读投影（文件名序）。"""
    store = ArtifactStore(workspace_dir)
    out_dir = _reports_dir(store)
    out = []
    for p in sorted(out_dir.glob("impact_*.json")):
        doc = json.loads(p.read_text(encoding="utf-8"))
        doc["report_id"] = p.stem
        out.append(doc)
    return out
