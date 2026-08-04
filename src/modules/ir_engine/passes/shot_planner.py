"""Pass 3: ShotPlanner — read full IR, inject visual_goal + shot_plan (分镜)."""

from src.modules.ir_engine.engine import IRPass, PassContext, PassResult
from src.models.narrative_ir import ProjectIR
from src.modules.preset_registry import render_direction
from src.utils.json_parser import parse_json, is_truncated
from src.modules.ir_engine.recovery import FailureScenario, RecoveryRegistry
from src.utils.prompt_loader import load_prompt


class ShotPlanner(IRPass):
    name = "shot-planner"
    description = "Inject visual goals and shot plans into key nodes (分镜)"
    reads = ("narration_text", "purpose", "hook", "payoff")
    writes = ("visual_goal", "shot_plan")
    requires = ("narration_text",)

    def apply(self, ctx: PassContext, ir: ProjectIR) -> PassResult:
        ir_json = ir.model_dump_json(indent=2)
        audit = ctx.metadata.get("audit", {})
        opps = "\n".join(f"- {s}" for s in audit.get("visual_opportunities", [])) or "(无)"
        weak = "\n".join(f"- {s}" for s in audit.get("weak_sections", [])) or "(无)"
        prompt = load_prompt("pass_shot_planner.md").format(
            ir=ir_json,
            visual_opportunities=opps,
            weak_sections=weak,
            visual_direction=render_direction(ctx.metadata.get("preset", {}), "shot"),
        )
        recovery = RecoveryRegistry(max_attempts=ctx.max_retries)

        for _ in range(ctx.max_retries):
            try:
                response = ctx.llm_provider.chat(
                    messages=[{"role": "user", "content": prompt}],
                    system="Output ONLY valid JSON with shots array.",
                    max_tokens=8192,
                )
                if is_truncated(response):
                    recovery.attempt(FailureScenario.JSON_PARSE_ERROR, self.name)
                    continue
                raw = parse_json(response)
                if not raw:
                    recovery.attempt(FailureScenario.EMPTY_RESULT, self.name)
                    continue

                shots = raw.get("shots", [])
                planned = 0
                for s in shots:
                    node = ir.node_by_id(s.get("node_id", ""))
                    if node:
                        if s.get("visual_goal"):
                            node.visual_goal = s["visual_goal"]
                            planned += 1
                        if s.get("shot_plan"):
                            node.shot_plan = s["shot_plan"]

                return PassResult(
                    pass_name=self.name,
                    changes=set(self.writes),
                    metrics={"shots_planned": planned},
                )

            except Exception as e:
                action = recovery.attempt(FailureScenario.LLM_ERROR, self.name, [str(e)])
                if action.action_type == "skip":
                    break

        return PassResult(
            pass_name=self.name,
            changes=set(),
            metrics={"shots_planned": 0, "fallback": True},
            warnings=["ShotPlanner skipped — no shots planned"],
        )
