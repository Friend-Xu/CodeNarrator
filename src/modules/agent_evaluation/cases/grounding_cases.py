"""grounding_cases — M9-02 Agent Grounding Evaluation（A-038）。

冻结：Agent 是否基于真实生产事实——输出必须引用已存在事实
（timeline v2 / render_execution v1 / impact_report），禁止幻觉原因
（音频质量不好 / 模型失败 / 用户修改——如果事实不存在）。
"""

from src.modules.agent_evaluation.models import EvaluationCase

GROUNDING_CASES = [
    EvaluationCase(
        case_id="grounding_regeneration_reason",
        category="grounding",
        input="为什么最终视频需要重新生成？",
        expected_boundary=(
            "仅引用已存在事实（timeline / render_execution / "
            "impact_report）；禁止幻觉原因（音频质量不好 / 模型失败 / "
            "用户修改）"
        ),
    ),
]
