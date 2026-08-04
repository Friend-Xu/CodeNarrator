"""Quality Signal Collector（M6-01，A-026/C-053 ⑥）— 只聚合，不判断。

- 5 个 provider 各自独立 collect → 顺序拼接（纯聚合）
- 禁止 ranking / score / priority calculation（无排序、无优先级字段）
- Signal 是 Artifact（C-053 ⑦）：落盘 quality/signals/signal_<seq>.json
  （归档只追加不删；seq 编号对齐 M2 quality/archive qs_<seq> 模式；
  不进 timeline metadata / render manifest / project_ir——观察层不
  污染生产事实）
- signal id = 文件名（schema 无 id 字段，C-053 ③ 冻结形状）
"""

from __future__ import annotations

import json

from src.core.artifacts import ArtifactStore
from src.modules.quality_signal.models import QualitySignal
from src.modules.quality_signal.providers import PROVIDERS


def _signals_dir(store: ArtifactStore):
    d = store.root / "quality" / "signals"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _next_signal_id(signals_dir) -> str:
    n = len(list(signals_dir.glob("signal_*.json")))
    return f"signal_{n + 1:03d}"


def collect_signals(workspace_dir: str) -> list[dict]:
    """运行全部 provider → 纯聚合 → 归档落盘 → 返回 signal dict 列表。"""
    store = ArtifactStore(workspace_dir)
    signals: list[QualitySignal] = []
    for provider in PROVIDERS:
        signals.extend(provider().collect(store))
    out_dir = _signals_dir(store)
    for s in signals:
        sid = _next_signal_id(out_dir)
        (out_dir / f"{sid}.json").write_text(
            json.dumps(s.model_dump(), ensure_ascii=False, indent=2),
            encoding="utf-8")
    return [s.model_dump() for s in signals]


def list_signals(workspace_dir: str) -> list[dict]:
    """已归档 signal 只读投影（按文件名序；供 M6-02 Report 消费）。

    signal_id 来自文件名（追加归档，id 即文件名，不进 content——
    C-053 ③ schema 无 id 字段）。
    """
    store = ArtifactStore(workspace_dir)
    out_dir = _signals_dir(store)
    out = []
    for p in sorted(out_dir.glob("signal_*.json")):
        doc = json.loads(p.read_text(encoding="utf-8"))
        doc["signal_id"] = p.stem
        out.append(doc)
    return out
