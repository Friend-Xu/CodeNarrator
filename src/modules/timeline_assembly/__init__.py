"""timeline_assembly — M4-04 Timeline Assembly（A-016/C-044）。

scene/audio/boundaries → Timeline IR v0.1（确定性组装，无 LLM）。
"""

from .assembly import TIMELINE_ARTIFACT, assemble_timeline

__all__ = ["TIMELINE_ARTIFACT", "assemble_timeline"]
