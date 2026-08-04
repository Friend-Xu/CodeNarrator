"""final_composition — M4-06A Final Composition Contract（A-018/C-046）。

Chapter Render Artifact → Final Composition → Final Media Artifact。
"""

from .provider import (EXT_BY_COMPOSER, FORMAT_BY_COMPOSER,
                       FFmpegConcatProvider, CompositionProvider,
                       MockCompositionProvider, create_composer)
from .runtime import (COMPOSITION_CHECKPOINT_KEY, FINAL_ARTIFACT,
                      FINAL_MANIFEST_PATH, run_final_composition)

__all__ = ["COMPOSITION_CHECKPOINT_KEY", "EXT_BY_COMPOSER",
           "FFmpegConcatProvider", "FINAL_ARTIFACT", "FINAL_MANIFEST_PATH",
           "FORMAT_BY_COMPOSER", "CompositionProvider",
           "MockCompositionProvider", "create_composer",
           "run_final_composition"]
