"""章节大纲模型 — outline.json"""

from pydantic import BaseModel, Field


class OutlineStep(BaseModel):
    step_id: str = Field(description="如 ch_01_s01")
    narration_ref: str = Field(description="引用的口播句 ID")
    visual_goal: str = ""
    interaction: str = "fade_in"
    duration_sec: int = 10
    asset_refs: list[str] = Field(default_factory=list)


class OutlineChapter(BaseModel):
    chapter_id: str = Field(description="如 ch_01")
    title: str = ""
    goal: str = ""
    steps: list[OutlineStep] = Field(default_factory=list)
    info_pool: list[str] = Field(default_factory=list, description="每章视觉素材点：数字/代码片段/对比项/案例")


class Outline(BaseModel):
    outline_id: str = ""
    chapters: list[OutlineChapter] = Field(default_factory=list)
