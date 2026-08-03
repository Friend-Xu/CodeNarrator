"""IR Creation Engine — pass-based progressive enrichment.

Adapted from:
  - xDSL: ModulePass (frozen dataclass), PassPipeline (sequential apply)
  - Sieves: Task._call(docs) -> docs enrichment pattern
  - Looplet: scenario-based recovery registry
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, ClassVar, Optional

from src.models.narrative_ir import ProjectIR
from src.utils.file_io import write_json


@dataclass
class PassContext:
    """Shared context available to all passes (xDSL MLContext pattern)."""
    workspace_dir: str
    source_text: str = ""
    llm_provider: Any = None
    max_retries: int = 3
    strict: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def checkpoint_dir(self) -> Path:
        p = Path(self.workspace_dir) / "planning" / "checkpoints"
        p.mkdir(parents=True, exist_ok=True)
        return p


@dataclass
class PassResult:
    """Output of a single pass execution."""
    pass_name: str
    changes: set[str] = field(default_factory=set)
    metrics: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


class IRPass(ABC):
    """One enrichment pass: ProjectIR -> ProjectIR (adapted from xDSL ModulePass).

    - name: ClassVar for registration (xDSL pattern)
    - apply(ctx, ir): single abstract method
    - reads/writes/requires: dependency tracking
    """

    name: ClassVar[str] = ""
    description: ClassVar[str] = ""
    reads: ClassVar[tuple[str, ...]] = ()
    writes: ClassVar[tuple[str, ...]] = ()
    requires: ClassVar[tuple[str, ...]] = ()

    @abstractmethod
    def apply(self, ctx: PassContext, ir: ProjectIR) -> PassResult:
        """Execute this pass. Mutate ir in-place. Return PassResult."""
        ...

    def check_requires(self, ir: ProjectIR) -> list[str]:
        """Verify pre-conditions. Returns list of missing requirements."""
        missing = []
        if not self.requires:
            return missing  # 无前置要求的 pass（如首个）不做节点检查
        nodes = ir.all_nodes()
        if not nodes:
            return ["no nodes in IR"]
        for field_name in self.requires:
            for node in nodes:
                val = getattr(node, field_name, None)
                if not val or (isinstance(val, str) and not val.strip()):
                    missing.append(f"{node.id}: {field_name} is empty")
        return missing


@dataclass
class PassPipeline:
    """Ordered sequence of IRPass instances (adapted from xDSL PassPipeline)."""

    passes: list[IRPass]
    callback: Optional[Callable[[IRPass, ProjectIR, PassResult], None]] = None

    def apply(self, ctx: PassContext, ir: ProjectIR) -> ProjectIR:
        for i, p in enumerate(self.passes):
            missing = p.check_requires(ir)
            if missing:
                msg = f"{p.name}: prerequisites not met — {missing[:5]}"
                if ctx.strict:
                    raise PreConditionError(msg)
                ctx.metadata.setdefault("warnings", []).append(msg)

            result = p.apply(ctx, ir)

            if result.warnings:
                ctx.metadata.setdefault("warnings", []).extend(result.warnings)

            if self.callback:
                self.callback(p, ir, result)

            _checkpoint(ir, ctx, i, p.name)

        return ir


def _checkpoint(ir: ProjectIR, ctx: PassContext, index: int, pass_name: str):
    ckpt = ctx.checkpoint_dir()
    path = ckpt / f"v{index + 1}_{pass_name}.json"
    write_json(str(path), ir.model_dump())


class PreConditionError(Exception):
    pass
