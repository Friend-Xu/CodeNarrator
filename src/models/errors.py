"""Pipeline error hierarchy — inspired by n8n's NodeOperationError / NodeApiError pattern.

Each pipeline phase has its own error type, carrying phase-specific context.
All inherit from PipelineError so callers can catch broadly or specifically.
"""

from typing import Optional


class PipelineError(RuntimeError):
    """Base error for any pipeline phase failure."""
    phase: str = "pipeline"

    def __init__(self, message: str, cause: Optional[Exception] = None):
        self.cause = cause
        super().__init__(message)


class CollectionError(PipelineError):
    """Source collection failed (git clone, file extraction, etc.)."""
    phase = "collection"

    def __init__(self, message: str, repo_url: str = "", cause: Optional[Exception] = None):
        self.repo_url = repo_url
        super().__init__(message, cause)


class UnderstandingError(PipelineError):
    """LLM-based repo understanding failed after all retries."""
    phase = "understanding"

    def __init__(self, message: str, model: str = "", attempts: int = 0, cause: Optional[Exception] = None):
        self.model = model
        self.attempts = attempts
        super().__init__(message, cause)


class PlanningError(PipelineError):
    """Topic planning failed after all retries."""
    phase = "planning"

    def __init__(self, message: str, audience: str = "", attempts: int = 0, cause: Optional[Exception] = None):
        self.audience = audience
        self.attempts = attempts
        super().__init__(message, cause)


class BuildingError(PipelineError):
    """Scene building failed after all retries."""
    phase = "building"

    def __init__(self, message: str, chapter_count: int = 0, attempts: int = 0, cause: Optional[Exception] = None):
        self.chapter_count = chapter_count
        self.attempts = attempts
        super().__init__(message, cause)


class AssemblyError(PipelineError):
    """IR assembly or validation failed."""
    phase = "assembly"

    def __init__(self, message: str, cause: Optional[Exception] = None):
        super().__init__(message, cause)


class RenderError(PipelineError):
    """HTML / output rendering failed."""
    phase = "render"

    def __init__(self, message: str, output_dir: str = "", cause: Optional[Exception] = None):
        self.output_dir = output_dir
        super().__init__(message, cause)


class ConfigError(PipelineError):
    """Configuration missing or invalid (API key, model, etc.)."""
    phase = "config"

    def __init__(self, message: str, key: str = "", cause: Optional[Exception] = None):
        self.key = key
        super().__init__(message, cause)
