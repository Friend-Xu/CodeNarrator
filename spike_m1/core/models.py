"""最小 IR 模型（spike 版）— 只覆盖垂直切片需要的字段。

对齐：方案书第七章 / Runtime-State v2.3.1。
"""

from pydantic import BaseModel, Field


class Material(BaseModel):
    title: str
    source_type: str
    source: str
    size_chars: int | None = None
    file_count: int | None = None
    files: list[str] = Field(default_factory=list)


class StepPurpose(BaseModel):
    intent: str  # 6 词封闭表：explain/compare/show_impl/show_relation/show_evolution/recap
    key_message: str
    audience_need: str | None = None


class ScriptStep(BaseModel):
    id: str  # n_001
    purpose: StepPurpose
    narration: str
    duration_sec: int
    visual_hint: str = ""


class SceneBody(BaseModel):
    kind: str = "text"
    content: str = ""


class SceneIR(BaseModel):
    type: str  # M1 注册 4 类：statement/comparison/code/flow
    step_id: str
    headline: str = ""
    body: list[SceneBody] = Field(default_factory=list)
    code: str | None = None
    language: str | None = None
    highlight: list[str] = Field(default_factory=list)
    nodes: list[dict] = Field(default_factory=list)
    edges: list[dict] = Field(default_factory=list)
    items: list[dict] = Field(default_factory=list)
