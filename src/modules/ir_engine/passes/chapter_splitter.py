"""Pass 1: ChapterSplitter — source text -> chapters + nodes (本线 only)."""

from src.modules.ir_engine.engine import IRPass, PassContext, PassResult
from src.models.narrative_ir import ProjectIR, ChapterIR, NarrativeNode
from src.utils.json_parser import parse_json
from src.modules.ir_engine.recovery import FailureScenario, RecoveryRegistry
from src.utils.prompt_loader import load_prompt


class ChapterSplitter(IRPass):
    name = "chapter-splitter"
    description = "Divide source into chapters and nodes, fill narration (本线)"
    writes = ("purpose", "narration_text")
    requires = ()

    def apply(self, ctx: PassContext, ir: ProjectIR) -> PassResult:
        audit = ctx.metadata.get("audit", {})
        prompt = load_prompt("pass_chapter_splitter.md").format(
            source=ctx.source_text,
            content_type=audit.get("content_type", "general"),
            target_audience=audit.get("target_audience", ""),
            natural_breaks="\n".join(audit.get("natural_breaks", [])) or "(无建议)",
            redundancies="\n".join(audit.get("redundancies", [])) or "(未检测到)",
        )
        recovery = RecoveryRegistry(max_attempts=ctx.max_retries)

        for _ in range(ctx.max_retries):
            try:
                response = ctx.llm_provider.chat(
                    messages=[{"role": "user", "content": prompt}],
                    system="Output ONLY valid JSON, no extra text.",
                    max_tokens=8192,
                )
                raw = parse_json(response)
                if not raw:
                    recovery.attempt(FailureScenario.EMPTY_RESULT, self.name)
                    continue

                ir.title = raw.get("title", ir.title)
                ir.source_path = raw.get("source_path", ir.source_path)
                ir.chapters = []
                for ch_data in raw.get("chapters", []):
                    nodes = []
                    for n_data in ch_data.get("nodes", []):
                        nodes.append(NarrativeNode(
                            id=n_data["id"],
                            chapter_id=ch_data["id"],
                            purpose=n_data.get("purpose", ""),
                            narration_text=n_data.get("narration_text", ""),
                            duration_sec=n_data.get("duration_sec", 8.0),
                        ))
                    ir.chapters.append(ChapterIR(
                        id=ch_data["id"],
                        title=ch_data.get("title", ""),
                        nodes=nodes,
                    ))

                total_nodes = len(ir.all_nodes())
                if total_nodes == 0:
                    recovery.attempt(FailureScenario.EMPTY_RESULT, self.name)
                    continue

                return PassResult(
                    pass_name=self.name,
                    changes=set(self.writes),
                    metrics={"chapters": len(ir.chapters), "nodes": total_nodes},
                )

            except Exception as e:
                action = recovery.attempt(FailureScenario.LLM_ERROR, self.name, [str(e)])
                if action.action_type == "skip":
                    break

        return _fallback_split(ctx, ir)


def _fallback_split(ctx: PassContext, ir: ProjectIR) -> PassResult:
    paragraphs = [p.strip() for p in ctx.source_text.split("\n\n") if p.strip()][:20]
    nodes = []
    for i, para in enumerate(paragraphs):
        nodes.append(NarrativeNode(
            id=f"n_{i+1:03d}",
            chapter_id="ch_01",
            purpose=para.split("。")[0][:80],
            narration_text=para[:300],
            duration_sec=8.0,
        ))
    ir.title = ir.title or "Untitled"
    ir.chapters = [ChapterIR(id="ch_01", title="正文", nodes=nodes)]
    return PassResult(
        pass_name="chapter-splitter",
        changes=set(ChapterSplitter.writes),
        metrics={"chapters": 1, "nodes": len(nodes), "fallback": True},
    )
