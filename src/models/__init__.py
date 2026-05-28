from .common import Metadata, SourceBundle
from .understanding import ProjectUnderstanding
from .planning import Chapter, Outline
from .scenes import EvidenceRef, VisualPlan, Scene
from .presentation import ColorScheme, Style, PresentationIR, DARK_TECH, LIGHT_MINIMAL, ACADEMIC, CORPORATE, THEME_PRESETS, resolve_style

__all__ = [
    "Metadata",
    "SourceBundle",
    "ProjectUnderstanding",
    "Chapter",
    "Outline",
    "EvidenceRef",
    "VisualPlan",
    "Scene",
    "ColorScheme",
    "Style",
    "PresentationIR",
    "DARK_TECH",
    "LIGHT_MINIMAL",
    "ACADEMIC",
    "CORPORATE",
    "THEME_PRESETS",
    "resolve_style",
]
