from typing import Optional
from pydantic import BaseModel, Field

from .common import Metadata
from .understanding import ProjectUnderstanding
from .planning import Outline
from .scenes import Scene


class ColorScheme(BaseModel):
    """Named colors for a theme — inspired by Slidev's theme token system."""
    bg: str = Field(default="#0d1117", description="Page background")
    surface: str = Field(default="#161b22", description="Card/code block background")
    text: str = Field(default="#e6edf3", description="Primary text")
    text_secondary: str = Field(default="#8b949e", description="Muted/secondary text")
    accent: str = Field(default="#00D4AA", description="Primary accent (links, highlights)")
    accent_dim: str = Field(default="#008066", description="Dimmed accent (borders, hover)")
    code_bg: str = Field(default="#0d1117", description="Code block background")
    code_text: str = Field(default="#e6edf3", description="Code block text")
    border: str = Field(default="#30363d", description="Border color")
    shadow: str = Field(default="rgba(0,0,0,0.4)", description="Shadow color")


class Style(BaseModel):
    """Presentation styling — theme presets inspired by Slidev's theme system."""
    theme: str = Field(default="dark-tech", description="Theme preset name")
    primary_color: str = Field(default="#00D4AA", description="Primary accent override (hex)")
    font_family: str = Field(default="system-ui, sans-serif")
    color_scheme: ColorScheme = Field(default_factory=ColorScheme)
    border_radius: str = Field(default="8px", description="Border radius for cards/buttons")
    transition: str = Field(default="fade", description="Slide transition animation")


# ── Theme presets (Slidev-inspired) ──────────────────────────────────────────

DARK_TECH = Style(
    theme="dark-tech",
    primary_color="#00D4AA",
    color_scheme=ColorScheme(
        bg="#0d1117",
        surface="#161b22",
        text="#e6edf3",
        text_secondary="#8b949e",
        accent="#00D4AA",
        accent_dim="#008066",
        code_bg="#0d1117",
        code_text="#e6edf3",
        border="#30363d",
        shadow="rgba(0,0,0,0.4)",
    ),
)

LIGHT_MINIMAL = Style(
    theme="light-minimal",
    primary_color="#2563eb",
    color_scheme=ColorScheme(
        bg="#ffffff",
        surface="#f6f8fa",
        text="#1f2328",
        text_secondary="#656d76",
        accent="#2563eb",
        accent_dim="#1d4ed8",
        code_bg="#f6f8fa",
        code_text="#1f2328",
        border="#d0d7de",
        shadow="rgba(0,0,0,0.08)",
    ),
)

ACADEMIC = Style(
    theme="academic",
    primary_color="#8b5cf6",
    color_scheme=ColorScheme(
        bg="#faf5ff",
        surface="#ffffff",
        text="#2d1b69",
        text_secondary="#6d5a9c",
        accent="#8b5cf6",
        accent_dim="#7c3aed",
        code_bg="#1e1b4b",
        code_text="#e0e7ff",
        border="#e9d5ff",
        shadow="rgba(139,92,246,0.12)",
    ),
)

CORPORATE = Style(
    theme="corporate",
    primary_color="#0891b2",
    color_scheme=ColorScheme(
        bg="#f0fdfa",
        surface="#ffffff",
        text="#134e4a",
        text_secondary="#5f8b89",
        accent="#0891b2",
        accent_dim="#0e7490",
        code_bg="#0c4a6e",
        code_text="#cffafe",
        border="#ccfbf1",
        shadow="rgba(8,145,178,0.1)",
    ),
)

THEME_PRESETS: dict[str, Style] = {
    "dark-tech": DARK_TECH,
    "light-minimal": LIGHT_MINIMAL,
    "academic": ACADEMIC,
    "corporate": CORPORATE,
}


def resolve_style(style: Optional[Style] = None, preset: str = "dark-tech") -> Style:
    """Resolve a Style, filling missing fields from the named preset."""
    if style is None:
        return THEME_PRESETS.get(preset, DARK_TECH)
    base = THEME_PRESETS.get(style.theme, DARK_TECH)
    merged_cs = base.color_scheme.model_copy(update=style.color_scheme.model_dump(exclude_defaults=True))
    merged = base.model_copy(update={
        **style.model_dump(exclude={"color_scheme", "theme"}),
        "color_scheme": merged_cs,
        "theme": style.theme,
    })
    return merged


class PresentationIR(BaseModel):
    schema_version: str = Field(default="1.0", description="IR schema version")
    metadata: Metadata = Field(description="Presentation metadata")
    understanding: ProjectUnderstanding = Field(description="Repo understanding result")
    outline: Outline = Field(description="Presentation chapter outline")
    scenes: list[Scene] = Field(description="All scenes in order")
    style: Style = Field(default_factory=Style)
    render_plan: Optional[dict] = Field(
        default=None, description="Render configuration: {target, theme, aspect_ratio, auto_play}"
    )
