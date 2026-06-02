"""Job and status models for the daemon + controller + UI architecture."""

from pydantic import BaseModel, Field


class JobState(BaseModel):
    job_id: str = ""
    status: str = "pending"  # pending | running | done | failed | stopped
    stage: str = ""
    progress: float = 0.0
    started_at: str = ""
    error: str = ""


class LogEntry(BaseModel):
    id: int = 0
    level: str = "info"  # info | stage | error
    message: str = ""
    stage: str = ""
    timestamp: str = ""


class SystemStatus(BaseModel):
    project_id: str = ""
    stage: str = "init"
    current_chapter: str = ""
    completed_stages: list[str] = Field(default_factory=list)
    checkpoints: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    ui_page: str = "dashboard"
    is_busy: bool = False
    current_job: str = ""
    selected_node: str = ""
    selected_chapter: str = ""
    selected_step: str = ""
    output_paths: dict[str, str] = Field(default_factory=dict)
