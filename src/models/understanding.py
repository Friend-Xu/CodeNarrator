from typing import Optional
from pydantic import BaseModel, Field


class ArchitectureComponent(BaseModel):
    name: str = Field(description="Component name")
    description: str = Field(description="What it does")
    dependencies: list[str] = Field(default_factory=list, description="Depends on")


class CoreFeature(BaseModel):
    name: str = Field(description="Feature name")
    description: str = Field(description="What it enables")


class ExecutionStep(BaseModel):
    order: int = Field(description="Step order")
    description: str = Field(description="What happens at this step")
    involved_files: list[str] = Field(default_factory=list)


class ProjectUnderstanding(BaseModel):
    title: str = Field(description="Project name")
    summary: str = Field(description="One-paragraph summary of what this project does")
    problem: str = Field(description="The problem it solves")
    solution: str = Field(description="How it solves the problem")
    architecture: list[ArchitectureComponent] = Field(
        default_factory=list, description="Key architecture components"
    )
    core_features: list[CoreFeature] = Field(default_factory=list)
    execution_flow: list[ExecutionStep] = Field(default_factory=list)
    important_files: list[str] = Field(default_factory=list)
    tech_stack: list[str] = Field(default_factory=list)
    target_users: Optional[str] = Field(default=None, description="Who uses this project")

