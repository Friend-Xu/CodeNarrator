"""stale_explanation — 版本不一致解释（M8-02，C-064）。

事实来源：ArtifactStore stale_edges（版本边差）——解释为什么
subject 是 stale，不判断对错、不提出行动。
"""

from __future__ import annotations

from src.core.artifacts import ArtifactStore
from src.modules.explanation.models import EvidenceReference


def stale_causes(store: ArtifactStore, subject: str,
                 version: str) -> tuple[list[str], list[EvidenceReference]]:
    doc = store.read(subject)
    if doc is None:
        return [], []
    causes, evidence = [], []
    for e in store.stale_edges(subject):
        cause = (f"{e['artifact']} v{e['version']} → "
                 f"v{store.current_version(e['artifact'])} changed")
        causes.append(cause)
        evidence.append(EvidenceReference(
            source="artifact_graph", ref=subject,
            detail=f"{subject} {version} 依赖 {cause}"))
    return causes, evidence
