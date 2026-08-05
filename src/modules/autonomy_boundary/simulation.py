"""Safe Automation Sandbox（M10-03，A-039/C-073）— Simulation 服务。

- simulate：Agent/user 请求 → 描述性 Diff（registry 驱动，预期效果
  推演，不执行任何 run_*——F3 hash invariant）→ 落盘
  runtime/simulations/simulation_<seq>.json（Projection 可删重建）
- 流程契约：Simulation → Diff → Human Approval（M7-04 既有链）→
  Production Runtime；Simulation 自身无 apply/execute/approved
- requested_by 允许 agent——simulation 是读请求，不越权（M10
  "AI 最大自主权"的 v0.1 上限：最多 Simulation，永不执行）
"""

from __future__ import annotations

import json
from pathlib import Path

from src.core.artifacts import ArtifactStore
from src.modules.autonomy_boundary.models import (
    SimulationDiff,
    SimulationRequest,
    SimulationResult,
)
from src.modules.autonomy_boundary.registry import _entry


def _simulations_dir(store: ArtifactStore) -> Path:
    d = store.root / "runtime" / "simulations"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _next_simulation_id(sim_dir: Path) -> str:
    n = len(list(sim_dir.glob("simulation_*.json")))
    return f"simulation_{n + 1:03d}"


def _diff_for(store: ArtifactStore, capability: str,
              target: str) -> list[SimulationDiff]:
    """描述性预期效果（registry 驱动；未执行——不触碰任何 run_*）。"""
    c = _entry(capability)
    doc = store.read(target)
    return [SimulationDiff(
        target=target, action=c.action,
        expected_effect=(f"{c.action} → {target} v{doc['version']} → "
                         f"{target} v{doc['version'] + 1}"),
    )]


def simulate(workspace_dir: str, request: SimulationRequest) -> dict:
    """Simulation 请求 → 描述性 Diff（只读，零副作用——F3）。"""
    store = ArtifactStore(workspace_dir)
    _entry(request.capability)  # 不在 registry → ValueError
    if store.read(request.target) is None:
        raise ValueError(f"artifact 不存在: {request.target}")
    result = SimulationResult(
        simulation_id=_next_simulation_id(_simulations_dir(store)),
        capability=request.capability,
        target=request.target,
        requested_by=request.requested_by,
        diff=_diff_for(store, request.capability, request.target),
        status="simulated",
    )
    out_dir = _simulations_dir(store)
    (out_dir / f"{result.simulation_id}.json").write_text(
        json.dumps(result.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8")
    return result.model_dump()


def list_simulations(workspace_dir: str) -> list[dict]:
    """已归档 Simulation 快照只读投影（文件名序）。"""
    store = ArtifactStore(workspace_dir)
    out = []
    for p in sorted((store.root / "runtime" / "simulations").glob(
            "simulation_*.json")):
        out.append(json.loads(p.read_text(encoding="utf-8")))
    return out
