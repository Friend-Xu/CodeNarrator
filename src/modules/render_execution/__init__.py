"""render_execution — M4-05 Render Execution Contract（A-017/C-045）。

Timeline IR → Render Job → Renderer Adapter → Render Artifact。
"""

from .provider import (EXT_BY_PROVIDER, FORMAT_BY_PROVIDER, FFmpegRenderer,
                       MockRenderer, RendererProvider, create_renderer)
from .runtime import (RENDER_CHECKPOINT_KEY, RENDER_EXECUTION_ARTIFACT,
                      RENDER_OUTPUT_DIR, run_render_execution)

__all__ = ["EXT_BY_PROVIDER", "FFmpegRenderer", "FORMAT_BY_PROVIDER",
           "MockRenderer", "RENDER_CHECKPOINT_KEY", "RENDER_EXECUTION_ARTIFACT",
           "RENDER_OUTPUT_DIR", "RendererProvider", "create_renderer",
           "run_render_execution"]
