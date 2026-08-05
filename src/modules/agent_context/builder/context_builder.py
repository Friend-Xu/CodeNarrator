"""Context Builder（M8-01，A-035/C-062）— 确定性聚合，无 LLM。

将已有 Production Intelligence 数据组织成 Agent 可消费的只读上下文：
providers 各自独立消费一个事实域 → AgentContext（纯引用，不复制
事实）；decision_log_ref 只读（C-062 ⑤）。

- Context 是 Projection 不是存储（C-062 ①）：写
  runtime/agent_context.json 为 Derived Cache（可删重建——
  F2：删除不影响 Artifact Graph；重新 build 结果一致）
- 不产生事实、不缓存决策、不修改生产状态（F1：hash invariant）
"""

from __future__ import annotations

import json

from src.core.artifacts import ArtifactStore
from src.modules.agent_context.models import (
    AgentContext,
    CapabilitiesRef,
    ContextProject,
    DecisionLogRef,
    ImpactRef,
    PlansRef,
    SignalsRef,
)
from src.modules.agent_context.providers import (
    plans_ref,
    production_state_ref,
    related_capabilities,
    reports_ref,
    signals_ref,
)

CONTEXT_CACHE = "runtime/agent_context.json"


def _latest_decision(store: ArtifactStore) -> str:
    """decision_log.jsonl 最新条目 id（只读引用；无日志 → 空）。"""
    log = store.root / "session" / "decision_log.jsonl"
    if not log.exists():
        return ""
    lines = [l for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not lines:
        return ""
    import json as _json
    return str(_json.loads(lines[-1]).get("id", ""))


def build_context(workspace_dir: str) -> dict:
    """聚合 providers → AgentContext（确定性；相同 Graph → 相同输出，F5）。"""
    store = ArtifactStore(workspace_dir)
    ctx = AgentContext(
        context_version="0.1",
        project=ContextProject(workspace_id=store.root.name),
        production_state=production_state_ref(workspace_dir),
        quality=SignalsRef(signals_ref=signals_ref(workspace_dir)),
        impact=ImpactRef(reports_ref=reports_ref(workspace_dir)),
        regeneration=PlansRef(plans_ref=plans_ref(workspace_dir)),
        capabilities=CapabilitiesRef(related=related_capabilities()),
        decision_log_ref=DecisionLogRef(latest=_latest_decision(store)),
    )
    cache = store.root / CONTEXT_CACHE
    cache.write_text(json.dumps(ctx.model_dump(), ensure_ascii=False,
                                indent=2), encoding="utf-8")
    return ctx.model_dump()


def read_context(workspace_dir: str) -> dict | None:
    """已 build 的 Context 缓存（只读；无 → None，重新 build 可重建）。"""
    p = ArtifactStore(workspace_dir).root / CONTEXT_CACHE
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
