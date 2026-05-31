"""Pipeline 错误分层 — 借鉴 n8n 的 NodeOperationError 模式。

每个 pipeline 阶段对应专属错误类型，携带阶段上下文信息。
"""

from typing import Optional


class PipelineError(RuntimeError):
    """所有 pipeline 阶段失败的基类。"""
    phase: str = "pipeline"

    def __init__(self, message: str, cause: Optional[Exception] = None):
        self.cause = cause
        super().__init__(message)


class InputError(PipelineError):
    """输入规范化失败。"""
    phase = "input"

    def __init__(self, message: str, source_path: str = "", cause: Optional[Exception] = None):
        self.source_path = source_path
        super().__init__(message, cause)


class ScriptError(PipelineError):
    """口播稿规划失败。"""
    phase = "script"

    def __init__(self, message: str, model: str = "", attempts: int = 0, cause: Optional[Exception] = None):
        self.model = model
        self.attempts = attempts
        super().__init__(message, cause)


class SceneError(PipelineError):
    """分镜构建失败。"""
    phase = "scene"

    def __init__(self, message: str, chapter_id: str = "", attempts: int = 0, cause: Optional[Exception] = None):
        self.chapter_id = chapter_id
        self.attempts = attempts
        super().__init__(message, cause)


class ChapterError(PipelineError):
    """章节网页生成失败。"""
    phase = "chapter"

    def __init__(self, message: str, chapter_id: str = "", cause: Optional[Exception] = None):
        self.chapter_id = chapter_id
        super().__init__(message, cause)


class AudioError(PipelineError):
    """音频合成失败。"""
    phase = "audio"

    def __init__(self, message: str, step_id: str = "", cause: Optional[Exception] = None):
        self.step_id = step_id
        super().__init__(message, cause)


class RenderError(PipelineError):
    """渲染导出失败。"""
    phase = "render"

    def __init__(self, message: str, output_dir: str = "", cause: Optional[Exception] = None):
        self.output_dir = output_dir
        super().__init__(message, cause)


class ConfigError(PipelineError):
    """配置缺失或无效。"""
    phase = "config"

    def __init__(self, message: str, key: str = "", cause: Optional[Exception] = None):
        self.key = key
        super().__init__(message, cause)
