"""Scene IR：6 类 tagged union + Capability Registry + 强校验 — 对齐方案书第七章。

Scene IR = 视觉意图层（认知结构类型）：只表达"什么内容"，不表达"怎么呈现"。
Anti-patterns 由 schema 强制：extra="forbid" 拒绝布局/动画/custom_html 等未知字段。

Scene Type Rule：类型描述观众理解动作，非视觉形式；换成另一个技术主题仍成立。
"""

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

SCENE_TYPES = ("statement", "comparison", "code", "flow", "timeline", "summary")
KINDS = ("text", "code", "concept", "list", "reference")


class SharedElement(BaseModel):
    """允许的共享元素（第二道封闭闸门，类型级白名单见 CAPABILITY_REGISTRY）。"""
    model_config = ConfigDict(extra="forbid")

    kind: Literal["text", "code", "concept", "list", "reference"]
    content: str = ""
    language: str | None = None  # kind=code 时
    items: list[str] = Field(default_factory=list)  # kind=list 时
    source: str | None = None  # kind=reference 时 → 素材池条目（pending 允许，A-001）


class StatementScene(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["statement"]
    purpose: str
    headline: str
    body: list[SharedElement] = Field(default_factory=list)


class ComparisonItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    points: list[str] = Field(default_factory=list)


class ComparisonScene(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["comparison"]
    purpose: str
    items: list[ComparisonItem] = Field(min_length=2, max_length=4)  # 2≤n≤4
    body: list[SharedElement] = Field(default_factory=list)


class CodeScene(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["code"]
    purpose: str
    language: str = ""
    snippet: str = Field(min_length=1)
    explanation: str = ""  # 复用共享 text，不单独发明结构
    highlight: list[str] = Field(default_factory=list)  # Semantic Highlight：只声明突出哪个
    body: list[SharedElement] = Field(default_factory=list)


class FlowNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    label: str = ""


class FlowEdge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    from_: str = Field(alias="from")
    to: str
    label: str = ""


class FlowScene(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["flow"]
    purpose: str
    nodes: list[FlowNode] = Field(min_length=1)
    edges: list[FlowEdge] = Field(default_factory=list)
    body: list[SharedElement] = Field(default_factory=list)


class TimelineEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    at: str
    label: str
    detail: str = ""


class TimelineScene(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["timeline"]
    purpose: str
    entries: list[TimelineEntry] = Field(min_length=1)
    body: list[SharedElement] = Field(default_factory=list)


class SummaryScene(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["summary"]
    purpose: str
    points: list[str] = Field(min_length=1)
    body: list[SharedElement] = Field(default_factory=list)


SceneIR = Annotated[
    Union[StatementScene, ComparisonScene, CodeScene, FlowScene,
          TimelineScene, SummaryScene],
    Field(discriminator="type"),
]
scene_adapter: TypeAdapter = TypeAdapter(SceneIR)

# Capability Registry：每种类型限定的 kind 白名单（不是全局自由组合）
CAPABILITY_REGISTRY: dict[str, set[str]] = {
    "statement": {"text", "code", "concept", "list", "reference"},
    "comparison": {"text", "code", "concept"},
    "code": {"text", "code", "concept"},
    "flow": {"text", "reference"},
    "timeline": {"text", "reference"},
    "summary": {"text", "concept", "list"},
}


def parse_scene(data: dict) -> BaseModel:
    """Agent 输出强校验：discriminated union 按 type 判别，extra=forbid 拒绝越权字段。"""
    return scene_adapter.validate_python(data)


def registry_violations(scene: BaseModel) -> list[str]:
    """Capability Registry 校验：scene body 里出现白名单外 kind → 违规清单。"""
    stype = scene.type
    allowed = CAPABILITY_REGISTRY.get(stype, set())
    violations = []
    for el in getattr(scene, "body", []) or []:
        if el.kind not in allowed:
            violations.append(f"{stype} 不允许 kind={el.kind}（白名单 {sorted(allowed)}）")
    return violations
