"""Quality Signal Collection + Report（M6-01/02，A-026~027/C-053~054）。

确定性事实传感器层 + 人类可读投影：Signal 产生事实、Report 展示
事实、Correction 改变事实——三层职责分离；不产生内容决策、不修改
Artifact、不替代 Human Correction（C-052 六条冻结）。
"""

from src.modules.quality_signal.collector import (
    collect_signals,
    list_signals,
)
from src.modules.quality_signal.models import (
    REPORT_VERSION,
    SIGNAL_TYPES,
    SIGNAL_VERSION,
    QualityReport,
    QualitySignal,
    SignalSource,
    SignalTarget,
)
from src.modules.quality_signal.providers import PROVIDERS
from src.modules.quality_signal.report import (
    generate_report,
    latest_report,
)

__all__ = ["collect_signals", "list_signals", "generate_report",
           "latest_report", "PROVIDERS", "SIGNAL_TYPES", "SIGNAL_VERSION",
           "REPORT_VERSION", "QualitySignal", "QualityReport",
           "SignalSource", "SignalTarget"]
