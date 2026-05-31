"""来源元信息 — source_meta.json"""

from pydantic import BaseModel, Field


class SourceOrigin(BaseModel):
    title: str = ""
    author: str = ""
    url: str = ""


class SourceMeta(BaseModel):
    source_id: str = Field(description="来源唯一标识")
    source_type: str = Field(default="markdown")
    origin: SourceOrigin = Field(default_factory=SourceOrigin)
    files: list[str] = Field(default_factory=list)
    extracted_assets: list[str] = Field(default_factory=list)
