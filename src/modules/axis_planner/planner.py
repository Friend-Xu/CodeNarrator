"""Axis Planner — delegates to IR Creation Engine for pass-based enrichment.

Uses IRPass + PassPipeline (xDSL pattern):
  Pass 1: ChapterSplitter → chapters + nodes (本线)
  Pass 2: HookInjector  → hook + payoff (主线)
  Pass 3: ShotPlanner   → visual_goal + shot_plan (分镜)
"""

from pathlib import Path

from src.llm.factory import create_planning_provider
from src.models.narrative_ir import ProjectIR
from src.modules.ir_engine import PassPipeline, PassContext, PASSES_MVP
from src.utils.file_io import read_text, write_json
from .validator import validate_project_ir, format_results


def plan_axes(source_md_path: str, workspace_dir: str, audit: dict = None) -> str:
    """Run IR creation engine: ChapterSplitter → HookInjector → ShotPlanner.

    Args:
        audit: ContentAudit dict from content_audit stage. Injected into PassContext.metadata
               for pass prompts, and persisted into ProjectIR fields.
    """
    if audit is None:
        audit = {}

    source_text = read_text(source_md_path)
    provider = create_planning_provider()

    ctx = PassContext(
        workspace_dir=workspace_dir,
        source_text=source_text,
        llm_provider=provider,
        max_retries=3,
    )
    ctx.metadata["audit"] = audit

    ir = ProjectIR(
        content_type=audit.get("content_type", "general"),
        target_audience=audit.get("target_audience", ""),
    )
    pipeline = PassPipeline(PASSES_MVP)
    ir = pipeline.apply(ctx, ir)

    errors = validate_project_ir(ir)
    report = format_results(errors)
    print(f"  IR: {len(ir.chapters)} chapters, {len(ir.all_nodes())} nodes")
    print(f"  Validation: {report}")
    for w in ctx.metadata.get("warnings", []):
        print(f"  ⚠ {w}")

    planning_dir = Path(workspace_dir) / "planning"
    planning_dir.mkdir(parents=True, exist_ok=True)
    out_path = planning_dir / "project_ir.json"
    write_json(str(out_path), ir.model_dump())

    return str(out_path)
