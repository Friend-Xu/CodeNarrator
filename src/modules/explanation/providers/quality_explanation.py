"""quality_explanation — 质量信号解释（M8-02，C-064）。

事实来源：M6-01 已归档 signals（target.ref == subject）——引用
signal 说明存在的事实异常观察，不解释为"质量问题"（Signal ≠
Score，C-052）。
"""

from __future__ import annotations

from src.core.artifacts import ArtifactStore
from src.modules.explanation.models import EvidenceReference
from src.modules.quality_signal.collector import list_signals


def quality_causes(store: ArtifactStore, subject: str,
                   version: str) -> tuple[list[str], list[EvidenceReference]]:
    causes, evidence = [], []
    for s in list_signals(str(store.root)):
        if s.get("target", {}).get("ref") != subject:
            continue
        cause = f"quality signal {s['signal_id']}: {s['signal_type']}"
        causes.append(cause)
        evidence.append(EvidenceReference(
            source="quality_signal", ref=s["signal_id"],
            detail=f"{subject} {version} 存在信号 {s['signal_type']}"))
    return causes, evidence
