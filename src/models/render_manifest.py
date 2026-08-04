"""RenderManifest — 渲染计划（M4-01 Render Manifest Runtime，C-041）。

Manifest 是 M4 的单一输入：M3 是 Proposal → Artifact，M4 是
Render Manifest → Media Runtime。它是"渲染计划"，不是 Artifact 复制——
只声明：引用了哪些 scene、每个 scene 的视觉方向、每章的渲染默认。

来源（确定性，无 LLM）:
- chapter.theme 来自 scene_plan（compile 时经 preset_theme 派生写入）
- scene 级 visual_direction 来自 preset.visual_direction 快照
  （当前全局一致，结构保留 scene 级 = 为未来 scene 级覆盖留位）
- render_defaults 来自 preset.rendering_defaults

硬校验: extra="forbid" 拒绝未知字段；所有字段 required。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.models.creative_preset import (RenderingDefaults, VisualDirection)

MANIFEST_VERSION = "1.0"


class SourceContext(BaseModel):
    """创作方向来源（决策溯源：这份渲染计划来自哪个 preset）。"""

    model_config = ConfigDict(extra="forbid")

    preset_id: str = Field(min_length=1, pattern=r"^[a-z0-9_]+$")
    preset_version: int = Field(ge=1)


class SceneRenderRef(BaseModel):
    """单个 scene 的渲染声明：引用 scene_id + 视觉方向 + 决策锚点。

    M4-02（C-042）: scene_type 来自确认的 scene 资产（SceneIR 六类）；
    scene_artifact_version 记录 confirmed scene 资产版本（preview 模式
    = None）——C-036 单跳 stale 的锚点。
    """

    model_config = ConfigDict(extra="forbid")

    scene_id: str = Field(min_length=1)
    scene_type: str = Field(min_length=1)
    visual_direction: VisualDirection
    scene_artifact_version: int | None = None


class ChapterRenderDeclaration(BaseModel):
    """单章渲染声明：主题 + scene 引用 + 叙事引用 + 渲染默认 + 音频引用。"""

    model_config = ConfigDict(extra="forbid")

    chapter_id: str = Field(min_length=1)
    title: str = ""
    theme: str = Field(min_length=1, description="渲染器可查的 theme 名（THEMES 键）")
    narration_ref: str = Field(min_length=1, description="格式: script/<chapter_id>")
    scene_refs: list[SceneRenderRef] = Field(min_length=1)
    render_defaults: RenderingDefaults
    audio_ref: str | None = Field(
        default=None,
        description="M4-03（C-043）: audio artifact 引用（audio/artifacts/...）"
                    "；narration_ref 保持 script 来源不覆盖")


class RenderManifest(BaseModel):
    """渲染计划——M4 渲染链路的单一输入（renders/manifest.json）。"""

    model_config = ConfigDict(extra="forbid")

    manifest_version: Literal["1.0"] = MANIFEST_VERSION
    project_id: str = Field(min_length=1)
    source_context: SourceContext
    chapters: list[ChapterRenderDeclaration] = Field(min_length=1)
