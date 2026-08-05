"""Signal → Candidate 规则引擎（M6-03，A-028/C-055 ③）— 确定性模板映射。

Signal Pattern + Correction Template = Candidate Proposal（无 LLM）：

| Signal                    | Candidate                              |
|---------------------------|----------------------------------------|
| subtitle_boundary_gap     | subtitle_shift_candidate               |
|                           |   delta = -start_offset（对齐 boundary）|
| scene_empty_window        | scene_duration_adjustment_candidate    |
|                           |   delta 待人工（无事实可推导目标时长）   |
| audio_duration_mismatch   | review only（不产候选）                |
| artifact_stale            | regenerate_suggestion（建议重新生成）  |

- 只读 signal 归档（不修改 Signal——观察层）
- 候选落盘 quality/assisted_proposals/proposal_<seq>.json
- 不产生任何 Artifact Version（F1：timeline/render/final hash 不变）
- 无 apply/confidence/score（C-055 ②：Candidate Change 非 Action）
"""

from __future__ import annotations

import json

from src.core.artifacts import ArtifactStore
from src.modules.quality_signal.collector import list_signals
from src.modules.quality_signal.models.assisted_proposal import (
    AssistedCorrectionProposal,
    AssistedProposalTarget,
)

MODEL = "rule_based_v0"


def _proposals_dir(store: ArtifactStore):
    d = store.root / "quality" / "assisted_proposals"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _next_proposal_id(proposals_dir) -> str:
    n = len(list(proposals_dir.glob("proposal_*.json")))
    return f"proposal_{n + 1:03d}"


def _candidate_for(signal: dict) -> AssistedCorrectionProposal | None:
    """Signal → Candidate 模板映射（确定性；无事实可推导 → 不编造）。"""
    stype = signal["signal_type"]
    target = signal.get("target", {})
    if stype == "subtitle_boundary_gap":
        # 对齐 boundary：delta = -start_offset（boundary 是 primary
        # temporal source，C-044——确定性推导非 AI 判断）
        start_offset = signal.get("evidence", {}).get("start_offset")
        if start_offset is None:
            return None
        return AssistedCorrectionProposal(
            proposal_type="subtitle_shift_candidate",
            source_signal=signal["signal_id"],
            target=AssistedProposalTarget(
                artifact_type=target.get("artifact_type", "timeline"),
                artifact_ref=target.get("ref", "")),
            candidate_change={"delta": round(-float(start_offset), 3)},
            evidence={"signal": signal.get("evidence", {})},
            generated_from={"model": MODEL})
    if stype == "scene_empty_window":
        # 目标时长无事实可推导——delta 待人工确定（不编造数值）
        return AssistedCorrectionProposal(
            proposal_type="scene_duration_adjustment_candidate",
            source_signal=signal["signal_id"],
            target=AssistedProposalTarget(
                artifact_type=target.get("artifact_type", "timeline"),
                artifact_ref=target.get("ref", "")),
            candidate_change={"delta": None,
                              "note": "需人工确定延长时长"},
            evidence={"signal": signal.get("evidence", {})},
            generated_from={"model": MODEL})
    if stype == "artifact_stale":
        # 建议类（非 patch 候选）：重新生成下游（Execution 权限在 M4）
        return AssistedCorrectionProposal(
            proposal_type="regenerate_suggestion",
            source_signal=signal["signal_id"],
            target=AssistedProposalTarget(
                artifact_type=target.get("artifact_type", ""),
                artifact_ref=target.get("ref", "")),
            candidate_change={"action": "regenerate"},
            evidence={"signal": signal.get("evidence", {})},
            generated_from={"model": MODEL})
    # audio_duration_mismatch → review only（不产候选）
    return None


def generate_candidates(workspace_dir: str) -> list[dict]:
    """对已归档 signals 生成候选（只读；不产生 Artifact Version，F1）。"""
    store = ArtifactStore(workspace_dir)
    out_dir = _proposals_dir(store)
    produced = []
    for signal in list_signals(workspace_dir):
        cand = _candidate_for(signal)
        if cand is None:
            continue
        pid = _next_proposal_id(out_dir)
        (out_dir / f"{pid}.json").write_text(
            json.dumps(cand.model_dump(), ensure_ascii=False, indent=2),
            encoding="utf-8")
        produced.append(cand.model_dump() | {"proposal_id": pid})
    return produced


def list_proposals(workspace_dir: str) -> list[dict]:
    """已生成候选只读投影（文件名序；供 GUI Assisted Suggestions）。"""
    store = ArtifactStore(workspace_dir)
    out_dir = _proposals_dir(store)
    out = []
    for p in sorted(out_dir.glob("proposal_*.json")):
        doc = json.loads(p.read_text(encoding="utf-8"))
        doc["proposal_id"] = p.stem
        out.append(doc)
    return out


def _proposal_path(store: ArtifactStore, proposal_id: str):
    return store.root / "quality" / "assisted_proposals" / f"{proposal_id}.json"


def set_proposal_status(workspace_dir: str, proposal_id: str,
                        status: str) -> dict | None:
    """候选展示状态转变（generated → accepted_for_review / dismissed）。

    只改候选自身状态（候选层事实）；不产生 Artifact Version（F1）；
    修复仍走 M5（F2）。
    """
    store = ArtifactStore(workspace_dir)
    p = _proposal_path(store, proposal_id)
    if not p.exists():
        raise ValueError(f"候选不存在: {proposal_id}")
    if status not in ("accepted_for_review", "dismissed"):
        raise ValueError(f"非法状态转变: {status}")
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["status"] = status
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=2),
                 encoding="utf-8")
    return doc | {"proposal_id": proposal_id}
