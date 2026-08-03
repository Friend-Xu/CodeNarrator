"""IR 模型（Artifact 层，无业务）— 对齐方案书第七章 / Runtime-State v2.3.1。

Script 是第一公民：步 = 最小创作单元（narration + purpose + visual_hint + duration + audio 指针）。
"""

from pydantic import BaseModel, ConfigDict, Field

INTENTS = ("explain", "compare", "show_impl", "show_relation", "show_evolution", "recap")
INTENT_PATTERN = "^(" + "|".join(INTENTS) + ")$"


class Material(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    source_type: str  # file | dir | github
    source: str
    size_chars: int | None = None
    file_count: int | None = None
    files: list[str] = Field(default_factory=list)


class Fact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    statement: str
    source_ref: str  # 源引用：material 条目路径/段落，防编造
    confidence: float = Field(default=1.0, ge=0, le=1)


class Knowledge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    facts: list[Fact] = Field(default_factory=list)
    terms: dict[str, str] = Field(default_factory=dict)  # 术语表


class OutlineChapter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    purpose: str  # 本章观众将获得
    duration_sec: int = Field(ge=1, le=3600)


class Outline(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    total_duration_sec: int = Field(ge=1, le=3600)
    chapters: list[OutlineChapter] = Field(min_length=1)


class StepPurpose(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intent: str = Field(pattern=INTENT_PATTERN)  # 6 词封闭表，非自由文本
    key_message: str
    audience_need: str | None = None  # M1 保留 schema（nullable），M2 启用


class ScriptStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str  # n_001
    purpose: StepPurpose
    narration: str = Field(min_length=1)
    duration_sec: int = Field(ge=1, le=600)
    visual_hint: str = ""
    audio: dict | None = None  # {"artifact_id": "audio_n_001"} — 派生资产指针，不带版本


class Chapter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    purpose: str
    duration_sec: int
    steps: list[ScriptStep] = Field(min_length=1)


class Script(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    series_id: str = ""  # 系列预留
    chapters: list[Chapter] = Field(min_length=1)
