"""QualityReport v0.1 — Quality Signal 的人类可读投影（M6-02，A-027/C-054）。

C-054 冻结语义：
- Report 是视图，不是新的事实层——不产生新质量事实、不改变 Signal
  生命周期（Signal=事实、Report=展示、Correction=修改，三者分离）
- Report 不拥有事实：只引用已归档 signal（source_snapshot）；
  issue/priority/score 全部禁止（extra="forbid" + 无此类字段）
- summary 是统计不是评分（total/error/warning 计数；无 score/health）
- Report 是 snapshot 不是动态查询：引用生成时刻的已归档 signal 集，
  旧 Report 不随 Signal 变化（C-054 ⑤）
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

REPORT_VERSION = "0.1"


class SignalRef(BaseModel):
    """Report 对已归档 signal 的引用（文件名即 id；追加归档无版本演化，
    version 恒 1 预留——引用锚点，非质量事实）。"""

    model_config = ConfigDict(extra="forbid")

    ref: str = Field(min_length=1)
    version: int = Field(ge=0)


class SourceSnapshot(BaseModel):
    """生成时刻的 signal 集（snapshot 锚点，C-054 ⑤）。"""

    model_config = ConfigDict(extra="forbid")

    signals: list[SignalRef]


class ReportSummary(BaseModel):
    """统计，不是评分（C-054 ②——禁 quality_score / health）。"""

    model_config = ConfigDict(extra="forbid")

    total: int = Field(ge=0)
    error: int = Field(ge=0)
    warning: int = Field(ge=0)


class SignalGroup(BaseModel):
    """按 signal_type 分组（collect 出现序，不排序——无优先级语义）。"""

    model_config = ConfigDict(extra="forbid")

    signal_type: str = Field(min_length=1)
    signals: list[str]


class QualityReport(BaseModel):
    """Signal 人类可读投影（只读视图，不承载任何修改语义）。"""

    model_config = ConfigDict(extra="forbid")

    report_version: Literal["0.1"] = REPORT_VERSION
    source_snapshot: SourceSnapshot
    summary: ReportSummary
    groups: list[SignalGroup]
