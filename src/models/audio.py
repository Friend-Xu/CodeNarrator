"""音频索引模型 — audio_index.json"""

from pydantic import BaseModel, Field


class AudioItem(BaseModel):
    step_id: str = Field(description="如 ch_01_s01")
    text: str = ""
    file: str = Field(default="", description="音频文件相对路径")
    duration_sec: float = 0
    status: str = Field(default="pending", description="pending | ready | error")


class AudioIndex(BaseModel):
    audio_set_id: str = ""
    items: list[AudioItem] = Field(default_factory=list)
