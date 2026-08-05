"""Explanation providers（M8-02）——每个 provider 从自己的事实域提取
cause/evidence（确定性，无 LLM；对齐 M6 Signal Provider 模式）。"""

from src.modules.explanation.providers.impact_explanation import impact_causes
from src.modules.explanation.providers.plan_explanation import plan_causes
from src.modules.explanation.providers.quality_explanation import quality_causes
from src.modules.explanation.providers.stale_explanation import stale_causes

__all__ = ["stale_causes", "quality_causes", "impact_causes",
           "plan_causes"]
