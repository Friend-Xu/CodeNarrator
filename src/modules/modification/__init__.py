"""Modification Loop（C-083）— 修改意图 → Change Proposal → Approval → 应用。"""

from .apply import apply_candidate, derive_impact
from .candidate import generate_candidates, operation_for
from .models import ExpectedImpact, ModificationProposal, ModificationTarget
from .resolver import resolve_target

__all__ = [
    "ModificationProposal", "ModificationTarget", "ExpectedImpact",
    "resolve_target", "generate_candidates", "operation_for",
    "apply_candidate", "derive_impact",
]
