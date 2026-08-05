"""Explanation Engine（M8-02，A-036/C-064）— 生产事实解释器。

- 输入：subject artifact（+ 当前治理世界事实）
- 输出：Explanation（确定性模板，无 LLM——C-064 ⑥）
- 组合 providers（stale / quality / impact / plan）→ cause +
  evidence（每条 cause 绑定 EvidenceReference——F2 句子级追溯）
- 不创造事实（F1：hash invariant）、不缓存（F3：即时生成——
  Context 变化 → Explanation 变化）、不行动（无 action/
  recommendation——F4/F6）
"""

from __future__ import annotations

from src.core.artifacts import ArtifactStore
from src.modules.explanation.models import (
    EvidenceReference,
    Explanation,
    ExplanationSubject,
)
from src.modules.explanation.providers import (
    impact_causes,
    plan_causes,
    quality_causes,
    stale_causes,
)

PROVIDERS = (stale_causes, quality_causes, impact_causes, plan_causes)


def explain(workspace_dir: str, subject_artifact: str) -> dict:
    """Production Context → Explanation（确定性；相同 Context 相同输出，F5）。"""
    store = ArtifactStore(workspace_dir)
    doc = store.read(subject_artifact)
    if doc is None:
        raise ValueError(f"artifact 不存在: {subject_artifact}")
    version = f"v{doc['version']}"

    causes: list[str] = []
    evidence: list[EvidenceReference] = []
    for provider in PROVIDERS:
        c, e = provider(store, subject_artifact, version)
        causes.extend(c)
        evidence.extend(e)

    if not causes:
        causes.append(f"{subject_artifact} {version} 无版本不一致或质量信号")

    narrative = (f"{subject_artifact} {version} 需要重新生成。"
                 f"原因：{'；'.join(causes)}。"
                 f"证据：{', '.join(ev.ref for ev in evidence) or '无'}。")

    return Explanation(
        explanation_version="0.1",
        source_context={"artifact": "agent_context", "version": "001"},
        subject=ExplanationSubject(artifact=subject_artifact,
                                   version=version),
        cause=causes,
        evidence=evidence,
        narrative=narrative,
    ).model_dump()
