"""Pipeline Runner — state-machine based pipeline orchestration.

Inspired by Claude Code's 7 recovery paths + 10 termination conditions pattern.
Each stage maps to a deterministic state transition with explicit fallback strategy.
"""

import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional

from src.collector.collector import SourceCollector
from src.understanding.analyzer import RepoAnalyzer
from src.planner.planner import TopicPlanner
from src.builder.builder import SceneBuilder
from src.ir.assembler import IRAssembler
from src.ir.exporter import export_ir
from src.adapters.html.renderer import render_html
from src.models.errors import PipelineError, ConfigError
from src.models.presentation import resolve_style

logger = logging.getLogger(__name__)


class Stage(Enum):
    COLLECT = "collect"
    UNDERSTAND = "understand"
    PLAN = "plan"
    BUILD = "build"
    ASSEMBLE = "assemble"
    DONE = "done"
    FAILED = "failed"


@dataclass
class PipelineState:
    """Mutable state carried through all pipeline stages."""
    repo_url: str
    audience: str = "developer"
    language: str = "zh-CN"
    theme: str = "dark-tech"
    branch: Optional[str] = None
    output_dir: str = "output"
    workspace_dir: str = "workspace"

    source_bundle: object = None
    understanding: object = None
    outline: object = None
    scenes: object = None

    current_stage: Stage = Stage.COLLECT
    stage_times: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    skip_collect: bool = False
    skip_understanding: bool = False
    skip_planning: bool = False
    skip_building: bool = False

    @property
    def repo_work_dir(self) -> str:
        repo_name = self.repo_url.rstrip("/").split("/")[-1].replace(".git", "")
        from pathlib import Path
        return str(Path(self.workspace_dir) / repo_name)

    @property
    def repo_output_dir(self) -> str:
        from pathlib import Path
        return str(Path(self.repo_work_dir) / self.output_dir)

    def record_warning(self, msg: str):
        self.warnings.append(msg)
        logger.warning(msg)


class PipelineRunner:
    """Orchestrate the full pipeline with state-machine semantics."""

    def run(self, state: PipelineState):
        """Execute all stages. Returns (success, state)."""
        stages = [
            (Stage.COLLECT, state.skip_collect),
            (Stage.UNDERSTAND, state.skip_understanding),
            (Stage.PLAN, state.skip_planning),
            (Stage.BUILD, state.skip_building),
            (Stage.ASSEMBLE, False),
        ]

        for stage, skip in stages:
            state.current_stage = stage
            try:
                if skip:
                    self._on_skip(state, stage)
                else:
                    self._execute_stage(state, stage)
            except PipelineError as e:
                self._on_stage_failure(state, stage, e)
                if not self._recover(state, stage):
                    return (False, state)

        state.current_stage = Stage.DONE
        return (True, state)

    def _execute_stage(self, state: PipelineState, stage: Stage):
        t0 = time.time()
        method = getattr(self, f"_stage_{stage.value}")
        method(state)
        elapsed = time.time() - t0
        state.stage_times[stage.value] = elapsed

    def _on_skip(self, state: PipelineState, stage: Stage):
        print(f"[{_stage_order(stage)}/5] {_stage_label(stage)} SKIPPED")

    def _on_stage_failure(self, state: PipelineState, stage: Stage, error: PipelineError):
        print(f"  [{stage.value}] FAILED: {error}")

    # ── Recovery ──────────────────────────────────────────────────────────

    def _recover(self, state: PipelineState, stage: Stage) -> bool:
        """Attempt recovery for the given stage. Returns True if pipeline can continue."""
        if stage == Stage.COLLECT:
            print("  Cannot recover from collection failure — pipeline stops.")
            return False

        if stage == Stage.UNDERSTAND:
            print("  Falling back to heuristic understanding (no LLM)...")
            state.understanding = _heuristic_understanding(state.source_bundle)
            state.record_warning("Used heuristic understanding (LLM analysis failed)")
            return True

        if stage == Stage.PLAN:
            from src.planner.planner import _template_chapters
            chapters = _template_chapters(state.audience)
            total = sum(c.estimated_duration for c in chapters)
            from src.models.planning import Outline
            state.outline = Outline(chapters=chapters, target_total_duration=total)
            state.record_warning("Used template planning (LLM planning failed)")
            return True

        if stage == Stage.BUILD:
            from src.builder.builder import _build_fallback_scenes
            state.scenes = _build_fallback_scenes(state.outline)
            state.record_warning("Used fallback scenes (LLM building failed)")
            return True

        if stage == Stage.ASSEMBLE:
            print("  Cannot recover from assembly failure — pipeline stops.")
            return False

        return False

    # ── Stage implementations ─────────────────────────────────────────────

    def _stage_collect(self, state: PipelineState):
        print("[1/5] Collecting source files...")
        collector = SourceCollector()
        state.source_bundle = collector.collect(
            "github_repo", state.repo_url,
            branch=state.branch, workspace_dir=state.workspace_dir,
        )
        t = state.stage_times.get("collect", 0)
        n = len(state.source_bundle.files)
        print(f"  Extracted {n} files in {t:.1f}s")

    def _stage_understand(self, state: PipelineState):
        print("[2/5] Analyzing repository...")
        analyzer = RepoAnalyzer()
        state.understanding = analyzer.analyze(state.source_bundle, language=state.language)
        t = state.stage_times.get("understand", 0)
        tech = ", ".join(state.understanding.tech_stack) if state.understanding.tech_stack else "unknown"
        print(f"  Understood as: {state.understanding.title}")
        print(f"  Tech stack: {tech}")
        print(f"  Done in {t:.1f}s")

    def _stage_plan(self, state: PipelineState):
        print("[3/5] Planning chapters...")
        planner = TopicPlanner()
        state.outline = planner.plan(state.understanding, state.audience, language=state.language)
        t = state.stage_times.get("plan", 0)
        print(f"  Planned {len(state.outline.chapters)} chapters ({state.outline.target_total_duration}s)")
        for ch in state.outline.chapters:
            print(f"    - {ch.title} ({ch.estimated_duration}s)")
        print(f"  Done in {t:.1f}s")

    def _stage_build(self, state: PipelineState):
        print("[4/5] Building scenes...")
        builder = SceneBuilder()
        state.scenes = builder.build(
            state.source_bundle, state.understanding, state.outline, state.audience,
            language=state.language,
        )
        t = state.stage_times.get("build", 0)
        print(f"  Built {len(state.scenes)} scenes")
        for s in state.scenes:
            refs = len(s.evidence_refs)
            print(f"    - [{s.scene_id}] {s.title} ({s.estimated_duration}s, {refs} refs)")
        print(f"  Done in {t:.1f}s")

    def _stage_assemble(self, state: PipelineState):
        print("[5/5] Assembling output...")

        # Guard: assembly requires data from prior stages
        missing = []
        if state.understanding is None:
            missing.append("understanding")
        if state.outline is None:
            missing.append("outline")
        if state.scenes is None:
            missing.append("scenes")
        if missing:
            from src.models.errors import AssemblyError
            raise AssemblyError(
                f"Cannot assemble: missing data from prior stages: {missing}"
            )

        assembler = IRAssembler()
        style = resolve_style(preset=state.theme)
        ir = assembler.assemble(
            source_url=state.repo_url,
            understanding=state.understanding,
            outline=state.outline,
            scenes=state.scenes,
            audience=state.audience,
            language=state.language,
            style=style,
        )
        ir_path = export_ir(ir, output_dir=state.repo_output_dir)
        html_path = render_html(ir, output_dir=state.repo_output_dir)
        t = state.stage_times.get("assemble", 0)
        print(f"  IR saved: {ir_path}")
        print(f"  HTML saved: {html_path}")
        print(f"  Done in {t:.1f}s")


# ── Helpers ──────────────────────────────────────────────────────────────────

def _stage_order(stage: Stage) -> int:
    order = {
        Stage.COLLECT: 1, Stage.UNDERSTAND: 2, Stage.PLAN: 3,
        Stage.BUILD: 4, Stage.ASSEMBLE: 5
    }
    return order.get(stage, 0)


def _stage_label(stage: Stage) -> str:
    labels = {
        Stage.COLLECT: "Source collection",
        Stage.UNDERSTAND: "Repo understanding",
        Stage.PLAN: "Topic planning",
        Stage.BUILD: "Scene building",
        Stage.ASSEMBLE: "Assembly + export + HTML",
    }
    return labels.get(stage, str(stage))


def _heuristic_understanding(bundle):
    """Heuristic fallback when LLM understanding fails.

    Analyzes file extensions, directory structure, and key files
    to produce a basic ProjectUnderstanding without any LLM call.
    """
    from src.models.understanding import (
        ProjectUnderstanding, ArchitectureComponent, CoreFeature,
        ExecutionStep,
    )

    files = bundle.files
    repo_name = bundle.repo_name

    tech_stack = []
    ext_map = {
        ".py": "Python", ".ts": "TypeScript", ".tsx": "React+TS",
        ".js": "JavaScript", ".jsx": "React", ".rs": "Rust",
        ".go": "Go", ".java": "Java", ".kt": "Kotlin",
    }
    seen_langs = set()
    for path in files:
        for ext, lang in ext_map.items():
            if path.endswith(ext) and lang not in seen_langs:
                tech_stack.append(lang)
                seen_langs.add(lang)

    important = sorted(files.keys())[:10]
    arch = []
    dirs = set()
    for path in files:
        parts = path.split("/")
        if len(parts) > 1:
            dirs.add(parts[0])
    for d in sorted(dirs)[:5]:
        arch.append(ArchitectureComponent(name=d, description=f"Code in {d}/"))

    return ProjectUnderstanding(
        title=repo_name,
        summary=f"A {', '.join(tech_stack[:3]) or 'code'} project with {len(files)} files.",
        problem="(heuristic analysis — LLM analysis failed)",
        solution=f"Provides {repo_name} functionality across {len(dirs)} modules.",
        architecture=arch,
        core_features=[CoreFeature(name="Core logic", description="Main project functionality")],
        execution_flow=[
            ExecutionStep(order=1, description="Entry point execution",
                          involved_files=important[:3]),
        ],
        important_files=important,
        tech_stack=tech_stack,
    )
