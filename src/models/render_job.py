"""RenderJob / RenderExecution — 媒体执行层契约（M4-05，A-017/C-045）。

Render Job = 执行请求（不是渲染逻辑）：声明"用什么渲染什么"——
timeline 引用（版本锚点）+ 输出配置 + renderer provider。渲染逻辑在
provider（RendererProvider 抽象，同 AudioProvider 模式）。

RenderExecution = 执行结果 artifact 内容（ArtifactStore "render_execution"）：
记录 job 快照（timeline_ref + renderer + output，可追溯句: timeline v2 +
renderer config = render artifact）+ 每章产物/时长/状态。

硬校验：extra="forbid"；timeline_ref.version 由执行层与当前版本比对
（C-036 RC-2 依赖校验延续）。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RENDER_JOB_VERSION = "0.1"


class TimelineRef(BaseModel):
    """执行输入锚点：timeline artifact + 版本（C-036 版本边）。"""

    model_config = ConfigDict(extra="forbid")

    artifact: Literal["timeline"]
    version: int = Field(ge=1)


class RenderJobOutput(BaseModel):
    """输出配置：格式 + 分辨率（provider 消费；mock 记录不改变行为）。"""

    model_config = ConfigDict(extra="forbid")

    format: str = Field(min_length=1, description="mock | mp4（M4-06 扩展）")
    resolution: str = "1920x1080"


class RendererRef(BaseModel):
    """renderer provider 标识（registry 解析，不绑实现类）。"""

    model_config = ConfigDict(extra="forbid")

    provider: str = Field(min_length=1, description="mock | ffmpeg")


class RenderJob(BaseModel):
    """Render Job v0.1——执行请求（timeline 是唯一硬输入）。"""

    model_config = ConfigDict(extra="forbid")

    render_job_version: Literal["0.1"] = RENDER_JOB_VERSION
    timeline_ref: TimelineRef
    output: RenderJobOutput
    renderer: RendererRef


class RenderChapterResult(BaseModel):
    """单章执行结果：产物 + 时长（来自 timeline audio 项）。"""

    model_config = ConfigDict(extra="forbid")

    chapter_id: str = Field(min_length=1)
    artifact: str = Field(min_length=1, description="相对 workspace 路径")
    duration: float = Field(ge=0)
    status: Literal["done"]


class RenderExecution(BaseModel):
    """执行结果 artifact 内容——renders/final/ 产物清单 + job 快照。"""

    model_config = ConfigDict(extra="forbid")

    render_job_version: Literal["0.1"] = RENDER_JOB_VERSION
    timeline_ref: TimelineRef
    renderer: RendererRef
    output: RenderJobOutput
    chapters: list[RenderChapterResult] = Field(min_length=1)
