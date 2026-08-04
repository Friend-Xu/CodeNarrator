"""Quality Signal Collection（M6-01，A-026/C-053）— 确定性事实传感器层。

事实 Artifact → 确定性规则 → 异常 Signal；Signal 不产生内容决策、
不修改 Artifact、不替代 Human Correction（C-052 六条冻结）。
"""

from src.modules.quality_signal.collector import (
    collect_signals,
    list_signals,
)
from src.modules.quality_signal.models import (
    SIGNAL_TYPES,
    SIGNAL_VERSION,
    QualitySignal,
    SignalSource,
    SignalTarget,
)
from src.modules.quality_signal.providers import PROVIDERS

__all__ = ["collect_signals", "list_signals", "PROVIDERS", "SIGNAL_TYPES",
           "SIGNAL_VERSION", "QualitySignal", "SignalSource", "SignalTarget"]
