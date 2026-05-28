from pydantic import BaseModel, Field


class Chapter(BaseModel):
    title: str = Field(description="Chapter title")
    goal: str = Field(description="What the audience should understand after this chapter")
    estimated_duration: int = Field(
        default=60, ge=10, le=600, description="Estimated duration in seconds"
    )


class Outline(BaseModel):
    chapters: list[Chapter] = Field(description="Ordered list of presentation chapters")
    target_total_duration: int = Field(
        default=600, ge=60, le=3600, description="Target total duration in seconds"
    )

