"""CreativePreset — 创作方向预设（User Intent Layer 配置对象，C-039）。

Schema v0.2（M4-03，C-043）：新增 voice_direction（声音风格意图）。
来源可追溯（source/created_from）+ 可解释维度（非风格标签）。
定位：生成输入，不是决策结果；不进入 Artifact schema；不进 Decision Governance。
硬校验：extra="forbid" 拒绝未知字段；枚举收敛，扩风格走 schema 版本升级。
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = "0.2"


class PresetSource(str, Enum):
    BUILTIN = "builtin"
    WORKSPACE = "workspace"


class AudienceLevel(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class Tone(str, Enum):
    CLEAR = "clear"
    WARM = "warm"
    ENERGETIC = "energetic"
    CALM = "calm"
    PLAYFUL = "playful"
    AUTHORITATIVE = "authoritative"


class Pacing(str, Enum):
    SLOW = "slow"
    MEDIUM = "medium"
    FAST = "fast"


class HookStrategy(str, Enum):
    PROBLEM_FIRST = "problem_first"
    QUESTION_FIRST = "question_first"
    CONTRAST_FIRST = "contrast_first"
    STORY_FIRST = "story_first"
    NONE = "none"


class InformationDensity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class SentenceStyle(str, Enum):
    SHORT = "short"
    MEDIUM = "medium"
    LONG = "long"


class ExampleFrequency(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ColorSystem(str, Enum):
    LIGHT = "light"
    DARK = "dark"
    VIVID = "vivid"


class Typography(str, Enum):
    SYSTEM = "system"
    SERIF = "serif"
    MONO = "mono"


class Layout(str, Enum):
    SPLIT = "split"
    FULLSCREEN = "fullscreen"
    CARD = "card"


class MotionLanguage(str, Enum):
    STATIC = "static"
    SUBTLE = "subtle"
    DYNAMIC = "dynamic"


class IllustrationStyle(str, Enum):
    DIAGRAM = "diagram"
    SCREENSHOT = "screenshot"
    FLOW = "flow"
    ABSTRACT = "abstract"


class VoiceStyle(str, Enum):
    WARM = "warm"
    CLEAR = "clear"
    CALM = "calm"
    ENERGETIC = "energetic"


class VoiceSpeed(str, Enum):
    SLOW = "slow"
    MEDIUM = "medium"
    FAST = "fast"


class VoiceEmotion(str, Enum):
    NEUTRAL = "neutral"
    CALM = "calm"
    EXCITED = "excited"


class SubtitleStyle(str, Enum):
    BOTTOM = "bottom"
    HIGHLIGHTED = "highlighted"
    NONE = "none"


class TransitionStyle(str, Enum):
    CUT = "cut"
    FADE = "fade"
    SLIDE = "slide"


class BgmDirection(str, Enum):
    NONE = "none"
    AMBIENT = "ambient"
    ENERGETIC = "energetic"
    MINIMAL = "minimal"


class PresetRef(BaseModel):
    """来源引用（created_from）——workspace 快照的基准 preset。"""

    model_config = ConfigDict(extra="forbid")

    preset_id: str = Field(min_length=1, pattern=r"^[a-z0-9_]+$")
    preset_version: int = Field(ge=1)


class PresetDisplay(BaseModel):
    """唯一人工字段；其余卡面文案一律从参数投影（C-039 §7）。"""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=30)


class NarrativeDirection(BaseModel):
    """怎么讲——被 axis_planner 消费（A-010 §3 消费映射）。"""

    model_config = ConfigDict(extra="forbid")

    audience_level: AudienceLevel
    tone: Tone
    pacing: Pacing
    hook_strategy: HookStrategy
    information_density: InformationDensity
    sentence_style: SentenceStyle
    analogy: bool
    example_frequency: ExampleFrequency


class VisualDirection(BaseModel):
    """长什么样——storyboard/enrich/chapter 消费（layout+motion 本轮接）。"""

    model_config = ConfigDict(extra="forbid")

    color_system: ColorSystem
    typography: Typography
    layout: Layout
    motion_language: MotionLanguage
    illustration_style: IllustrationStyle


class RenderingDefaults(BaseModel):
    """渲染默认——render_export 消费（后续阶段接线）。"""

    model_config = ConfigDict(extra="forbid")

    subtitle_style: SubtitleStyle
    transition_style: TransitionStyle
    bgm_direction: BgmDirection


class VoiceDirection(BaseModel):
    """怎么配音（M4-03，C-043）——audio_runtime 消费。

    风格意图（生成输入），不是 Decision Object；声音具体选择（voice_id）
    经 M3 voice_identity 资产（Human 决策）或确定性映射解析。
    """

    model_config = ConfigDict(extra="forbid")

    style: VoiceStyle
    speed: VoiceSpeed
    emotion: VoiceEmotion


class CreativePreset(BaseModel):
    """创作方向预设 v0.1——用户"希望这个视频怎么讲/长什么样"的可解释声明。"""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = SCHEMA_VERSION
    preset_id: str = Field(min_length=1, pattern=r"^[a-z0-9_]+$")
    preset_version: int = Field(ge=1)
    source: PresetSource
    created_from: Optional[PresetRef] = None
    display: PresetDisplay
    narrative_direction: NarrativeDirection
    visual_direction: VisualDirection
    rendering_defaults: RenderingDefaults
    voice_direction: VoiceDirection

    @model_validator(mode="after")
    def _created_from_builtin_forbidden(self) -> "CreativePreset":
        if self.source == PresetSource.BUILTIN and self.created_from is not None:
            raise ValueError("builtin preset 不允许 created_from（仅 workspace 快照）")
        return self
