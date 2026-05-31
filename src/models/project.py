"""项目总配置 — project.json"""

from pydantic import BaseModel, Field


class StyleConfig(BaseModel):
    """风格配置。"""
    tone: str = Field(default="technical", description="语气: technical | casual | formal")
    pace: str = Field(default="medium", description="节奏: slow | medium | fast")
    theme: str = Field(default="dark-tech", description="主题名称")


class ProjectConfig(BaseModel):
    """项目总配置。"""
    project_id: str = Field(description="项目唯一标识")
    title: str = Field(description="项目标题")
    source_type: str = Field(default="markdown", description="markdown | srt | github | url")
    language: str = Field(default="zh-CN")
    target_duration_sec: int = Field(default=600)
    style: StyleConfig = Field(default_factory=StyleConfig)


# 4 套预设主题
THEME_PRESETS: dict[str, StyleConfig] = {
    "dark-tech": StyleConfig(tone="technical", pace="medium", theme="dark-tech"),
    "light-minimal": StyleConfig(tone="casual", pace="fast", theme="light-minimal"),
    "academic": StyleConfig(tone="formal", pace="slow", theme="academic"),
    "corporate": StyleConfig(tone="formal", pace="medium", theme="corporate"),
}
