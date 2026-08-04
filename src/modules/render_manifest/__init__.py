"""render_manifest — M4-01 Render Manifest Runtime（渲染计划边界）。

Manifest 是 M4 的单一输入（C-041/C-042）：builder 声明渲染计划
（preview = scene_plan-only transient；confirmed = MUST consume
confirmed scene artifact），validator 校验引用完整性；均确定性、无 LLM。
"""

from .builder import (MANIFEST_ARTIFACT, build_confirmed_manifest,
                      build_preview_manifest)
from .validator import load_manifest, validate_manifest

__all__ = ["MANIFEST_ARTIFACT", "build_confirmed_manifest",
           "build_preview_manifest", "load_manifest", "validate_manifest"]
