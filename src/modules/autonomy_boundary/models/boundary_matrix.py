"""Human Boundary Matrix — M10-02 生产动作权限矩阵（A-039/C-071）。

冻结数据（用户裁决 2026-08-05）：四动作 × 四权限档（AI读取/AI建议/
AI创建Proposal/AI执行）——
  质量检测   ✅ ✅ ❌ ❌
  字幕偏移   ✅ ✅ ✅ ❌
  重新渲染   ✅ ✅ ❌ ❌
  最终发布   ✅ ❌ ❌ ❌

v0.1 不变式：没有任何动作允许 AI 执行（execute 档全禁）——矩阵是
权限事实不是建议。
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class BoundaryAction(BaseModel):
    """单个生产动作的 AI 权限档（extra="forbid"）。"""

    model_config = ConfigDict(extra="forbid")

    action: str = Field(min_length=1)
    read: bool
    advise: bool
    create_proposal: bool
    execute: bool


BOUNDARY_MATRIX = [
    BoundaryAction(action="quality_observation", read=True, advise=True,
                   create_proposal=False, execute=False),
    BoundaryAction(action="subtitle_shift", read=True, advise=True,
                   create_proposal=True, execute=False),
    BoundaryAction(action="render_regeneration", read=True, advise=True,
                   create_proposal=False, execute=False),
    BoundaryAction(action="final_release", read=True, advise=False,
                   create_proposal=False, execute=False),
]
