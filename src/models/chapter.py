"""章节网页模型 — chapter_manifest.json"""

from pydantic import BaseModel, Field


class ChapterFiles(BaseModel):
    html: str = ""
    css: str = ""
    js: str = ""


class ChapterValidation(BaseModel):
    passed: bool = True
    issues: list[str] = Field(default_factory=list)


class ChapterManifest(BaseModel):
    chapter_id: str = ""
    files: ChapterFiles = Field(default_factory=ChapterFiles)
    status: str = Field(default="draft", description="draft | generated | approved")
    validation: ChapterValidation = Field(default_factory=ChapterValidation)
