"""Pass 2: HookInjector — read full IR, inject hook + payoff (主线)."""

from src.modules.ir_engine.engine import IRPass, PassContext, PassResult
from src.models.narrative_ir import ProjectIR
from src.utils.json_parser import parse_json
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
        )
        recovery = RecoveryRegistry(max_attempts=ctx.max_retries)

        for _ in range(ctx.max_retries):
            try:
                response = ctx.llm_provider.chat(
                    messages=[{"role": "user", "content": prompt}],
                    system="Output ONLY valid JSON with hooks array.",
                    max_tokens=4096,
                )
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

        return PassResult(
            pass_name=self.name,
            changes=set(),
            metrics={"hooks_injected": 0, "fallback": True},
            warnings=["HookInjector skipped — no hooks injected"],
        )
