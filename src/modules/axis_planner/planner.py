"""Axis Planner — delegates to IR Creation Engine for pass-based enrichment.

Uses IRPass + PassPipeline (xDSL pattern):
  Pass 1: ChapterSplitter → chapters + nodes (本线)
  Pass 2: HookInjector  → hook + payoff (主线)
  Pass 3: ShotPlanner   → visual_goal + shot_plan (分镜)
"""

from pathlib import Path

from src.llm.factory import create_planning_provider
from src.models.creative_preset import CreativePreset
from src.models.narrative_ir import ProjectIR
from src.modules.ir_engine import PassPipeline, PassContext, PASSES_MVP
from src.modules.preset_registry import BUILTIN_PRESETS, DEFAULT_PRESET_ID
from src.utils.file_io import read_text, write_json
from .validator import validate_project_ir, format_results


def plan_axes(source_md_path: str, workspace_dir: str, audit: dict = None,
              preset: CreativePreset | dict | None = None,
              generation_context: dict | None = None) -> str:
    """Run IR creation engine: ChapterSplitter → HookInjector → ShotPlanner.

    Args:
        audit: ContentAudit dict from content_audit stage. Injected into PassContext.metadata
               for pass prompts, and persisted into ProjectIR fields.
        preset: CreativePreset 对象（或可校验 dict）——创作方向预设（C-039）。
                None → 系统默认 technical_explainer（builtin 常量，不经 registry——
                C-039 实现约束：下游模块禁止自行读取 preset registry；
                解析唯一发生在 ScriptPipelineRunner）。
        generation_context: Runner 创建后传入（A-010 Phase 1）；None → 自建
               （直接调用兼容）。
    """
    if audit is None:
        audit = {}

    default_preset = preset is None
    if preset is None:
        preset = next(p for p in BUILTIN_PRESETS if p.preset_id == DEFAULT_PRESET_ID)
    elif not isinstance(preset, CreativePreset):
        preset = CreativePreset.model_validate(preset)  # 硬校验：非法枚举报错不降级

    if generation_context is None:
        generation_context = {
            "preset": {"id": preset.preset_id, "version": preset.preset_version},
            "source": preset.source.value,
            "default_preset": default_preset,
        }

    source_text = read_text(source_md_path)
    provider = create_planning_provider()

    ctx = PassContext(
        workspace_dir=workspace_dir,
        source_text=source_text,
        llm_provider=provider,
        max_retries=3,
    )
    ctx.metadata["audit"] = audit
    ctx.metadata["preset"] = preset.model_dump()

    ir = ProjectIR(
        content_type=audit.get("content_type", "general"),
        target_audience=audit.get("target_audience", ""),
        metadata={"generation_context": generation_context},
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
