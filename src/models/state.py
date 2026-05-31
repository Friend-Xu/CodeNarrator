"""项目状态管理模型 — workspace_state.json"""

from pydantic import BaseModel, Field


class Checkpoint(BaseModel):
    name: str = ""
    path: str = ""


class WorkspaceState(BaseModel):
    project_id: str = ""
    stage: str = Field(default="init", description="当前阶段")
    current_chapter: str = ""
    completed_stages: list[str] = Field(default_factory=list)
    checkpoints: list[Checkpoint] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
