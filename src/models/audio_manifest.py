"""AudioManifest — 音频产物清单（M4-03 Audio Runtime Contract，C-043）。

audio artifact = 产物；voice_identity = 生成输入——不混淆。
清单声明：本次音频生成用了什么输入（script/preset/voice）与产出了什么
（每章音频文件 + 时长）。确定性：TTS 完成后写，无评分。

硬校验：extra="forbid" 拒绝未知字段；所有字段 required。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AUDIO_MANIFEST_VERSION = "1.0"


class AudioSourceContext(BaseModel):
    """生成输入快照（溯源）：script 版本 + 创作方向 preset。"""

    model_config = ConfigDict(extra="forbid")

    script_version: int = Field(ge=0)
    preset_id: str = Field(min_length=1, pattern=r"^[a-z0-9_]+$")


class AudioVoiceIdentity(BaseModel):
    """实际使用的生成输入（voice_id 具体值 + provider 标识）。"""

    model_config = ConfigDict(extra="forbid")

    voice_id: str = Field(min_length=1)
    provider: str = Field(min_length=1)


class AudioChapter(BaseModel):
    """单章音频声明：引用 chapter + narration 来源 + 产物 + 时长。"""

    model_config = ConfigDict(extra="forbid")

    chapter_id: str = Field(min_length=1)
    narration_ref: str = Field(min_length=1, description="格式: script/<chapter_id>")
    audio_artifact: str = Field(min_length=1, description="如 audio/chapter_ch_01.wav")
    duration: float = Field(ge=0)


class AudioManifest(BaseModel):
    """音频产物清单——audio/audio_manifest.json（M4 渲染链的音频事实）。"""

    model_config = ConfigDict(extra="forbid")

    audio_manifest_version: Literal["1.0"] = AUDIO_MANIFEST_VERSION
    source_context: AudioSourceContext
    voice_identity: AudioVoiceIdentity
    chapters: list[AudioChapter] = Field(min_length=1)
