"""script_pipeline — 剧本段唯一执行入口（A-010）+ 工作区生命周期（A-011）+ 渲染计划（M4-01）。"""

from .runner import (PresetResolution, ScriptPipelineResult,
                     ScriptPipelineRunner, parse_preset_ref)
from .workspace import (PIPELINE_VERSION, STAGES, RenderResult,
                        ScriptWorkspace, WorkspaceRunResult)

__all__ = ["PIPELINE_VERSION", "STAGES", "PresetResolution",
           "ScriptPipelineResult", "ScriptPipelineRunner",
           "RenderResult", "ScriptWorkspace", "WorkspaceRunResult",
           "parse_preset_ref"]
