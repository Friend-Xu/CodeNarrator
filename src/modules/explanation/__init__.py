"""Production Explanation Engine（M8-02，A-036/C-064）— 生产事实解释器。

Production Context → Explanation → Human Understanding；只解释
"为什么"，不行动、不推荐（Explanation ≠ Fact / Action /
Recommendation）。
"""

from src.modules.explanation.engine import explain
from src.modules.explanation.models import (
    EXPLANATION_VERSION,
    EvidenceReference,
    Explanation,
    ExplanationSubject,
)

__all__ = ["explain", "EXPLANATION_VERSION", "Explanation",
           "ExplanationSubject", "EvidenceReference"]
