"""分镜计划模型 — scene_plan.json"""

from pydantic import BaseModel, Field


class SceneStep(BaseModel):
    step_id: str = Field(description="如 ch_01_s01")
    type: str = Field(default="text", description="text | code | diagram | animation | screenshot_needed | recording_needed | code_needed")
    title: str = Field(description="这一步画面展示什么（一句话中文描述）")
    narration_ref: str = ""


class SceneChapter(BaseModel):
    chapter_id: str = ""
    theme: str = "dark-tech"
    steps: list[SceneStep] = Field(default_factory=list)


class ScenePlan(BaseModel):
    scene_plan_id: str = ""
    chapters: list[SceneChapter] = Field(default_factory=list)
