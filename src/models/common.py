from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field


class Metadata(BaseModel):
    title: str = Field(description="Presentation title")
    source_url: str = Field(description="Original repo/tutorial URL")
    audience: Literal["beginner", "developer", "researcher", "investor", "product-demo"] = Field(
        default="developer", description="Target audience"
    )
    language: str = Field(default="zh-CN", description="Presentation language")
    generated_at: datetime = Field(default_factory=datetime.now, description="Generation timestamp")


class SourceBundle(BaseModel):
    repo_name: str = Field(description="Repository name")
    files: dict[str, str] = Field(
        default_factory=dict, description="Key files: {relative_path: content}"
    )

