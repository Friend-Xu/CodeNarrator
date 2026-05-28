from typing import Literal, Optional
from pydantic import BaseModel, Field


class EvidenceRef(BaseModel):
    file_path: str = Field(description="Relative file path in source repo")
    description: str = Field(default="", description="What this file proves/shows")
    highlight_lines: Optional[list[int]] = Field(
        default=None, description="Line range to highlight [start, end]"
    )


class VisualPlan(BaseModel):
    layout: Literal[
        "code-explainer", "diagram", "comparison",
        "title-slide", "bullet-list", "demo-walkthrough"
    ] = Field(default="bullet-list", description="Layout type for this scene")

    primary_visual: Optional[dict] = Field(
        default=None,
        description="Primary visual: {type: code|diagram|screenshot|text, file?, content?}",
    )
    secondary_visual: Optional[dict] = Field(
        default=None,
        description="Secondary visual, same shape as primary_visual",
    )
    animation_hint: Optional[str] = Field(
        default=None,
        description="Animation suggestion: step-reveal|fade-in|slide-left|none",
    )


class Scene(BaseModel):
    scene_id: str = Field(description="Unique scene identifier, e.g. 'scene-01'")
    title: str = Field(description="Scene title shown on screen")
    objective: str = Field(description="What this scene explains (内容线)")
    hook: Optional[str] = Field(
        default=None, description="Why the audience should keep watching (钩子线)"
    )
    payoff: Optional[str] = Field(
        default=None, description="What question this scene answers at the end"
    )
    narration: str = Field(description="Full narration text (spoken + subtitle)")
    visual_plan: VisualPlan = Field(default_factory=VisualPlan)
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)
    estimated_duration: int = Field(
        default=30, ge=5, le=300, description="Estimated duration in seconds"
    )

