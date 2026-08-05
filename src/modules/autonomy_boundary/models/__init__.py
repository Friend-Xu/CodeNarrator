"""autonomy_boundary models（M10，A-039/C-071~073）。"""

from src.modules.autonomy_boundary.models.boundary_matrix import (
    BOUNDARY_MATRIX,
    BoundaryAction,
)
from src.modules.autonomy_boundary.models.capability_registry import (
    AUTONOMY_REGISTRY,
    CAPABILITY_ACTORS,
    CAPABILITY_MODES,
    AutomationCapability,
    build_autonomy_registry,
)
from src.modules.autonomy_boundary.models.simulation import (
    SIMULATION_VERSION,
    SimulationDiff,
    SimulationRequest,
    SimulationResult,
)

__all__ = ["AutomationCapability", "AUTONOMY_REGISTRY",
           "build_autonomy_registry", "CAPABILITY_MODES",
           "CAPABILITY_ACTORS", "BoundaryAction", "BOUNDARY_MATRIX",
           "SimulationRequest", "SimulationResult", "SimulationDiff",
           "SIMULATION_VERSION"]
