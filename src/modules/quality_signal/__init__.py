"""Quality Signal Collection + Report + Assisted Proposal（M6-01~03）。

确定性事实传感器层 + 人类可读投影 + 候选修正生成层：Signal 产生
事实、Report 展示事实、Assisted Proposal 解释问题（候选）、
Correction 改变事实（M5 治理链）——四层职责分离；不产生内容决策、
不修改 Artifact、不替代 Human Correction（C-052 六条冻结）。
"""

from src.modules.quality_signal.candidate import (
    generate_candidates,
    list_proposals,
    set_proposal_status,
)
from src.modules.quality_signal.collector import (
    collect_signals,
    list_signals,
)
from src.modules.quality_signal.models import (
    ASSISTED_PROPOSAL_VERSION,
    REPORT_VERSION,
    SIGNAL_TYPES,
    SIGNAL_VERSION,
    AssistedCorrectionProposal,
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
           "latest_report", "generate_candidates", "list_proposals",
           "set_proposal_status", "PROVIDERS", "SIGNAL_TYPES",
           "SIGNAL_VERSION", "REPORT_VERSION",
           "ASSISTED_PROPOSAL_VERSION", "QualitySignal", "QualityReport",
           "AssistedCorrectionProposal", "SignalSource", "SignalTarget"]
