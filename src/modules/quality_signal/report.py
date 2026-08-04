"""Quality Report 生成器（M6-02，A-027/C-054）— Signal 人类可读投影。

- generate_report：读已归档 signals（list_signals）→ 统计/分组 →
  落盘 reports/report_<seq>.json（追加归档，旧 Report 不变化——
  snapshot 语义，C-054 ⑤）
- 只读 Signal（不修改、不删除——Projection invariant，验收 A）
- summary = 统计（total/error/warning 计数），非评分（验收 C）
- 无状态转变端点（reviewed/dismissed 属未来，C-054 ③：v0.1 只
  generated——report 文件存在即 generated）
"""

from __future__ import annotations

import json

from src.core.artifacts import ArtifactStore
from src.modules.quality_signal.collector import list_signals
from src.modules.quality_signal.models import (
    QualityReport,
    ReportSummary,
    SignalGroup,
    SignalRef,
    SourceSnapshot,
)


def _reports_dir(store: ArtifactStore):
    d = store.root / "quality" / "reports"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _next_report_id(reports_dir) -> str:
    n = len(list(reports_dir.glob("report_*.json")))
    return f"report_{n + 1:03d}"


def _group_by_type(signals: list[dict]) -> list[SignalGroup]:
    """按 signal_type 分组（首次出现序，不排序——无优先级语义，C-054 ⑥）。"""
    groups: dict[str, list[str]] = {}
    order: list[str] = []
    for s in signals:
        t = s["signal_type"]
        if t not in groups:
            groups[t] = []
            order.append(t)
        groups[t].append(s["signal_id"])
    return [SignalGroup(signal_type=t, signals=groups[t]) for t in order]


def generate_report(workspace_dir: str) -> dict:
    """从已归档 signals 生成 snapshot Report（不读动态状态、不改 Signal）。"""
    store = ArtifactStore(workspace_dir)
    signals = list_signals(workspace_dir)
    report = QualityReport(
        report_version="0.1",
        source_snapshot=SourceSnapshot(
            signals=[SignalRef(ref=s["signal_id"], version=1)
                     for s in signals]),
        summary=ReportSummary(
            total=len(signals),
            error=sum(1 for s in signals if s["severity"] == "error"),
            warning=sum(1 for s in signals if s["severity"] == "warning"),
        ),
        groups=_group_by_type(signals),
    )
    out_dir = _reports_dir(store)
    rid = _next_report_id(out_dir)
    (out_dir / f"{rid}.json").write_text(
        json.dumps(report.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8")
    return report.model_dump() | {"report_id": rid}


def latest_report(workspace_dir: str) -> dict | None:
    """最新 Report 只读投影（文件名序最后）；无 → None。"""
    store = ArtifactStore(workspace_dir)
    out_dir = store.root / "quality" / "reports"
    reports = sorted(out_dir.glob("report_*.json")) if out_dir.exists() else []
    if not reports:
        return None
    doc = json.loads(reports[-1].read_text(encoding="utf-8"))
    return doc | {"report_id": reports[-1].stem}
