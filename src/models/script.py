"""口播稿模型 — script.json"""

from pydantic import BaseModel, Field


class NarrationItem(BaseModel):
    id: str = Field(description="如 n_001")
    text: str = ""
    target_seconds: int = 8


class ScriptSection(BaseModel):
    section_id: str = Field(description="如 sec_01")
    title: str = ""
    narration: list[NarrationItem] = Field(default_factory=list)


class Script(BaseModel):
    script_id: str = ""
    language: str = "zh-CN"
    sections: list[ScriptSection] = Field(default_factory=list)
