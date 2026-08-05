"""quality_provider — Quality Signal 归档引用（M8-01，C-062 ③）。

引用 M6-01 已归档 signals（quality/signals/）的 id 列表（非内容
副本——详情重新读取 signal 文件）。
"""

from __future__ import annotations

from src.modules.quality_signal.collector import list_signals


def signals_ref(workspace_dir: str) -> list[str]:
    return [s["signal_id"] for s in list_signals(workspace_dir)]
