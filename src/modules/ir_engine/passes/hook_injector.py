"""Pass 2: HookInjector — read full IR, inject hook + payoff (主线)."""

from src.modules.ir_engine.engine import IRPass, PassContext, PassResult
from src.models.narrative_ir import ProjectIR
from src.modules.preset_registry import render_direction
from src.utils.json_parser import parse_json, is_truncated
from src.modules.ir_engine.recovery import FailureScenario, RecoveryRegistry
from src.utils.prompt_loader import load_prompt


class HookInjector(IRPass):
    name = "hook-injector"
    description = "Inject hooks and payoffs into existing nodes (主线)"
    reads = ("narration_text", "purpose")
    writes = ("hook", "payoff", "hook_resolved_at")
    requires = ("narration_text",)

    def apply(self, ctx: PassContext, ir: ProjectIR) -> PassResult:
        ir_json = ir.model_dump_json(indent=2)
        audit = ctx.metadata.get("audit", {})
        insights = "\n".join(f"- {s}" for s in audit.get("core_insights", [])) or "(无)"
        prompt = load_prompt("pass_hook_injector.md").format(
            ir=ir_json,
            core_insights=insights,
            hook_strategy=render_direction(ctx.metadata.get("preset", {}), "hook"),
        )
        recovery = RecoveryRegistry(max_attempts=ctx.max_retries)

        for _ in range(ctx.max_retries):
            try:
                response = ctx.llm_provider.chat(
                    messages=[{"role": "user", "content": prompt}],
                    system="Output ONLY valid JSON with hooks array.",
                    max_tokens=8192,
                )
                if is_truncated(response):
                    recovery.attempt(FailureScenario.JSON_PARSE_ERROR, self.name)
                    continue
                raw = parse_json(response)
                if not raw:
                    recovery.attempt(FailureScenario.EMPTY_RESULT, self.name)
                    continue

                hooks = raw.get("hooks", [])
                injected = 0
                for h in hooks:
                    node = ir.node_by_id(h.get("node_id", ""))
                    if node:
                        if h.get("hook"):
                            node.hook = h["hook"]
                            injected += 1
                        if h.get("payoff"):
                            node.payoff = h["payoff"]
                        if h.get("hook_resolved_at"):
                            node.hook_resolved_at = h["hook_resolved_at"]

                return PassResult(
                    pass_name=self.name,
                    changes=set(self.writes),
                    metrics={"hooks_injected": injected},
                )

            except Exception as e:
                action = recovery.attempt(FailureScenario.LLM_ERROR, self.name, [str(e)])
                if action.action_type == "skip":
                    break

        # 兜底：LLM 失败时保证 n_001 有开场钩子（视频前 5 秒决定留存）
        nodes = ir.all_nodes()
        injected = 0
        if nodes and not nodes[0].hook.strip():
            nodes[0].hook = _fallback_hook(nodes[0])
            injected = 1
        return PassResult(
            pass_name=self.name,
            changes=set(self.writes),
            metrics={"hooks_injected": injected},
            warnings=["HookInjector skipped — no hooks injected"] if not injected
            else ["HookInjector 降级：LLM 失败，n_001 使用确定性开场钩子"],
        )


def _fallback_hook(node) -> str:
    """LLM 失败时从 narration 首句构造开场钩子。"""
    import re
    text = node.narration_text.strip()
    first = re.split(r"[。！？!?]", text)[0].strip()
    return f"你有没有遇到过：{first}？"
