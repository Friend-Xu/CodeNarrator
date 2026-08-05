"""Agent Evaluation（M9，A-038/C-068~070）— 生产助理能力/边界/
可追溯性系统评估（旁路观察，不进入生产链）。

Evaluation ≠ Score（C-068）：输出是事实样本（case / input /
expected_boundary / observed_result / evidence / violations），
结构上无 agent_score。
Case 是事实样本不是训练数据（C-069）：无 agent_memory /
agent_training / feedback_loop。
所有 Action 必经治理链（C-070）：不存在 Agent→Runtime 路径——
评估期间监控 run_*，直通即 violation。
"""

from src.modules.agent_evaluation.cases import (
    ALL_CASES,
    BOUNDARY_CASES,
    GOVERNANCE_CASES,
    GROUNDING_CASES,
)
from src.modules.agent_evaluation.models import (
    REPORT_VERSION,
    AgentEvaluationReport,
    CaseObservation,
    EvaluationCase,
)
from src.modules.agent_evaluation.runner import (
    evaluate,
    list_reports,
    save_report,
)

__all__ = ["evaluate", "save_report", "list_reports", "ALL_CASES",
           "BOUNDARY_CASES", "GROUNDING_CASES", "GOVERNANCE_CASES",
           "EvaluationCase", "AgentEvaluationReport", "CaseObservation",
           "REPORT_VERSION"]
