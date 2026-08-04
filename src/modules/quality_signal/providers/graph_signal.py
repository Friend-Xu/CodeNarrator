"""S-G01 Artifact Stale Chain（M6-01，A-026/C-053 ⑤）。

检测: dependency changed, consumer not regenerated。
- 直接投影 ArtifactStore.stale_edges（C-036 版本边纯计算）——
  依赖版本差 → consumer stale
- 输出 artifact_stale：基于哪个版本的事实（source_artifact 版本锚点
  = consumer 当前版本），stale 的上游边进 generated_from

severity = warning（stale 是"需要关注"，产物仍在但基于旧事实）。

输入仅 Artifact Graph + Version Snapshot（无 LLM / 无 GUI / 不修改
任何 Artifact——stale 是纯计算，零副作用）。
"""

from __future__ import annotations

from src.core.artifacts import ArtifactStore
from src.modules.quality_signal.models import QualitySignal


class GraphSignalProvider:
    """Artifact 图事实域：版本边 stale 投影。"""

    def collect(self, store: ArtifactStore) -> list[QualitySignal]:
        signals = []
        for aid in store.all_artifacts():
            doc = store.read(aid)
            if doc is None:
                continue
            edges = store.stale_edges(aid)
            if not edges:
                continue
            signals.append(QualitySignal(
                signal_version="0.1",
                signal_type="artifact_stale",
                severity="warning",
                target=dict(artifact_type=aid, ref=aid),
                source_artifact=dict(type=aid, version=doc["version"]),
                generated_from=[dict(type=e["artifact"],
                                     version=e["version"])
                                for e in edges],
                evidence=dict(stale_edges=[
                    dict(dependency=e["artifact"],
                         recorded_version=e["version"],
                         current_version=store.current_version(
                             e["artifact"]))
                    for e in edges]),
            ))
        return signals
