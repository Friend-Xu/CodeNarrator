"""Axis Planner validator — hard validation rules for ProjectIR.

Two-layer validation (LLVM/MLIR pattern):
  Layer 1: Structural — fatal if violated
  Layer 2: Semantic / quality — warnings
"""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.models.narrative_ir import ProjectIR


class ValidationError:
    def __init__(self, level: str, code: str, message: str, node_id: str = ""):
        self.level = level
        self.code = code
        self.message = message
        self.node_id = node_id

    def __repr__(self) -> str:
        prefix = "[ERROR]" if self.level == "error" else "[WARN]"
        loc = f" ({self.node_id})" if self.node_id else ""
        return f"{prefix} {self.code}{loc}: {self.message}"


def validate_project_ir(ir: "ProjectIR") -> list[ValidationError]:
    errors: list[ValidationError] = []
    errors.extend(_validate_structure(ir))
    errors.extend(_validate_hook_closure(ir))
    errors.extend(_validate_hook_pacing(ir))
    errors.extend(_validate_shot_coverage(ir))
    errors.extend(_validate_dependencies(ir))
    errors.extend(_validate_duration(ir))
    return errors


def has_errors(results: list[ValidationError]) -> bool:
    return any(e.level == "error" for e in results)


def format_results(results: list[ValidationError]) -> str:
    if not results:
        return "All validations passed."
    lines = [repr(e) for e in results]
    error_count = sum(1 for e in results if e.level == "error")
    warn_count = sum(1 for e in results if e.level == "warning")
    lines.append(f"\n{error_count} errors, {warn_count} warnings")
    return "\n".join(lines)


def _validate_structure(ir: "ProjectIR") -> list[ValidationError]:
    errors = []
    nodes = ir.all_nodes()
    if not nodes:
        errors.append(ValidationError("error", "E001", "Project has no nodes"))
        return errors
    ids = [n.id for n in nodes]
    dupes = [id_ for id_, count in Counter(ids).items() if count > 1]
    for d in dupes:
        errors.append(ValidationError("error", "E002", f"Duplicate node ID: {d}", d))
    for node in nodes:
        if not node.narration_text.strip():
            errors.append(ValidationError("error", "E003",
                "narration_text is empty", node.id))
    for ch in ir.chapters:
        if ch.node_count < 3:
            errors.append(ValidationError("warning", "W001",
                f"Chapter {ch.id} has only {ch.node_count} nodes (min 3)"))
    return errors


def _validate_hook_closure(ir: "ProjectIR") -> list[ValidationError]:
    errors = []
    nodes = ir.all_nodes()
    id_set = {n.id for n in nodes}
    for node in nodes:
        if node.hook.strip() and not node.payoff.strip():
            if node.hook_resolved_at:
                if node.hook_resolved_at not in id_set:
                    errors.append(ValidationError("error", "E004",
                        f"Hook payoff target '{node.hook_resolved_at}' not found", node.id))
            else:
                errors.append(ValidationError("error", "E005",
                    "Hook has no payoff", node.id))
    return errors


def _validate_hook_pacing(ir: "ProjectIR") -> list[ValidationError]:
    errors = []
    for ch in ir.chapters:
        gap = 0
        for node in ch.nodes:
            if node.hook.strip() or node.payoff.strip():
                gap = 0
            else:
                gap += 1
                if gap > 4:
                    errors.append(ValidationError("warning", "W002",
                        f"Hook gap > 4 nodes", node.id))
                    gap = 0
    return errors


def _validate_shot_coverage(ir: "ProjectIR") -> list[ValidationError]:
    nodes = ir.all_nodes()
    with_shot = sum(1 for n in nodes if n.shot_plan.strip())
    coverage = with_shot / len(nodes) if nodes else 0
    if coverage < 0.3:
        return [ValidationError("warning", "W003",
            f"Shot plan coverage is {coverage:.0%} (target >= 30%)")]
    return []


def _validate_dependencies(ir: "ProjectIR") -> list[ValidationError]:
    errors = []
    nodes = ir.all_nodes()
    id_set = {n.id for n in nodes}
    for node in nodes:
        for dep in node.depends_on:
            if dep not in id_set:
                errors.append(ValidationError("error", "E006",
                    f"Dependency '{dep}' not found", node.id))
    visited: set[str] = set()
    stack: set[str] = set()

    def dfs(nid: str) -> bool:
        if nid in stack:
            return True
        if nid in visited:
            return False
        visited.add(nid)
        stack.add(nid)
        node = ir.node_by_id(nid)
        if node:
            for dep in node.depends_on:
                if dfs(dep):
                    errors.append(ValidationError("error", "E007",
                        f"Dependency cycle involving {nid} -> {dep}", nid))
        stack.discard(nid)
        return False

    for nid in id_set:
        dfs(nid)
    return errors


def _validate_duration(ir: "ProjectIR") -> list[ValidationError]:
    nodes = ir.all_nodes()
    if len(nodes) < 5:
        return [ValidationError("warning", "W004",
            f"Project has only {len(nodes)} nodes total")]
    return []
