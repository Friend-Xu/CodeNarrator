"""Regeneration Planner（M7-03，A-032/C-059）— 生产恢复建议图，不执行恢复。

- 输入：impact_report_ref + source_change（C-059 ③——引用既有
  Impact Report，禁用户直接指定 {"regenerate":"video"}）
- Step 来源 = Capability Registry（C-059 ⑤）：Artifact type →
  registry → run_* action；数据驱动（新增 artifact 只加表项，
  非 if 硬编码）；无 registry 的受影响 artifact → action
  "unknown_capability"（F3：不伪造）
- 步骤序 = 依赖拓扑（source → direct → transitive，同层稳定序）
- reason 只描述生产依赖变化（C-059 ⑥：不判断质量）
- Plan 不拥有执行权（C-059 ①）：无 apply/run API（F4）
- 快照追加归档 runtime/regeneration_plans/plan_<seq>.json
  （C-059 Snapshot：Plan 不是作品，不注册 ArtifactStore——F1）
"""

from __future__ import annotations

import json

from src.core.artifacts import ArtifactStore
from src.modules.production_intelligence.models.regeneration_plan import (
    PLAN_VERSION,
    PlanSource,
    PlanStep,
    RegenerationPlan,
)

# Capability Registry（C-059 ⑤：M4 既有 run_* 能力的唯一映射表）
CAPABILITY_REGISTRY = {
    "audio_manifest": "run_audio",
    "timeline": "run_timeline",
    "render_execution": "run_render_execution",
    "final_artifact": "run_final_composition",
}

UNKNOWN_CAPABILITY = "unknown_capability"


def _plans_dir(store: ArtifactStore):
    d = store.root / "runtime" / "regeneration_plans"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _next_plan_id(plans_dir) -> str:
    n = len(list(plans_dir.glob("plan_*.json")))
    return f"plan_{n + 1:03d}"


def _version_of(store: ArtifactStore, aid: str) -> str:
    doc = store.read(aid)
    return f"v{doc['version']}" if doc else ""


def _reason_for(store: ArtifactStore, aid: str, source_artifact: str) -> str:
    """生产依赖变化原因（C-059 ⑥：不判断质量，只描述依赖事实）。"""
    doc = store.read(aid)
    if doc is None:
        return "artifact missing"
    edges = store.stale_edges(aid)
    if edges:
        e = edges[0]
        return f"{e['artifact']} v{e['version']} → v{store.current_version(e['artifact'])} changed"
    return f"{source_artifact} dependency changed"


def _topo_steps(store: ArtifactStore, source_artifact: str,
                affected: list[str]) -> list[PlanStep]:
    """受影响 artifacts → 拓扑序步骤（source → direct → transitive）。

    同层按"被同层其他 artifact 依赖数"升序（consumer 排后——final
    依赖 render，render 必须先执行）；同数 alphabet 兜底稳定序。
    Capability Registry 映射，无 registry → unknown_capability。
    """
    direct = set(store.dependents(source_artifact))
    affected_set = set(affected)
    layers: list[list[str]] = [[], []]
    for a in sorted(affected_set):
        layers[0 if a in direct else 1].append(a)

    def _layer_key(a: str) -> tuple:
        doc = store.read(a) or {}
        deps_in_layer = sum(1 for e in doc.get("generated_from", [])
                            if e["artifact"] in affected_set)
        return (deps_in_layer, a)

    steps: list[PlanStep] = []
    order = 1
    for layer in layers:
        for a in sorted(layer, key=_layer_key):
            steps.append(PlanStep(
                order=order,
                action=CAPABILITY_REGISTRY.get(a, UNKNOWN_CAPABILITY),
                target=a,
                reason=_reason_for(store, a, source_artifact),
            ))
            order += 1
    return steps


def generate_plan(workspace_dir: str, impact_report_ref: str,
                  source_artifact: str) -> dict:
    """Impact Report + Artifact Graph → RegenerationPlan（只读，零副作用）。"""
    store = ArtifactStore(workspace_dir)
    doc = store.read(source_artifact)
    if doc is None:
        raise ValueError(f"artifact 不存在: {source_artifact}")
    report_path = (store.root / "runtime" / "impact_reports"
                   / f"{impact_report_ref}.json")
    if not report_path.exists():
        raise ValueError(f"impact 报告不存在: {impact_report_ref}")
    impact = json.loads(report_path.read_text(encoding="utf-8"))

    affected = [a["artifact"] for a in impact.get("affected", [])]
    plan = RegenerationPlan(
        plan_version=PLAN_VERSION,
        source=PlanSource(artifact=source_artifact,
                          version=_version_of(store, source_artifact)),
        impact_report_ref=impact_report_ref,
        steps=_topo_steps(store, source_artifact, affected),
        status="generated",
    )
    out_dir = _plans_dir(store)
    pid = _next_plan_id(out_dir)
    (out_dir / f"{pid}.json").write_text(
        json.dumps(plan.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8")
    return plan.model_dump() | {"plan_id": pid}


def list_plans(workspace_dir: str) -> list[dict]:
    """已归档 Plan 快照只读投影（文件名序）。"""
    store = ArtifactStore(workspace_dir)
    out_dir = _plans_dir(store)
    out = []
    for p in sorted(out_dir.glob("plan_*.json")):
        doc = json.loads(p.read_text(encoding="utf-8"))
        doc["plan_id"] = p.stem
        out.append(doc)
    return out
