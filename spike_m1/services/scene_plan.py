"""Scene Planning 链路（spike 版）— Intent Validator → Selection Matrix → Generator。

对齐：方案书第七章 Scene Planning 链路（2026-08-03 冻结）：
- 强制 planner.plan(step.purpose, step.narration)，禁止从 narration 直接生成 Scene Type
- intent 是内容世界词（6 封闭词表），Scene Type 是 renderer 世界词，经 Matrix 映射
- 触发条件不满足 → 降级优先；signal detection 只产生 hints，不修改 intent
"""

import re

from spike_m1.core.artifacts import ArtifactStore
from spike_m1.core.models import SceneIR

INTENTS = ["explain", "compare", "show_impl", "show_relation", "show_evolution", "recap"]

# Selection Matrix：declared intent + signal hints → 默认 scene（非硬约束）
MATRIX = {
    "explain": "statement",
    "compare": "comparison",
    "show_impl": "code",
    "show_relation": "flow",
    "show_evolution": "flow",
    "recap": "statement",
}

SIGNAL_PATTERNS = [
    (r"vs\.?|对比|差异|区别|比一比", "comparison"),
    (r"代码|实现|配置|permission|命令|参数", "code"),
    (r"流程|步骤|链路|顺序|过程", "flow"),
    (r"演进|历史|变化|从.*到", "flow"),
]

# Capability Registry（M1 注册 4 类；kind 白名单）
CAPABILITIES = {
    "statement": {"kinds": ["text", "code", "concept", "list", "reference"]},
    "comparison": {"kinds": ["text", "code", "concept"]},
    "code": {"kinds": ["text", "code", "concept"]},
    "flow": {"kinds": ["text", "reference"]},
}


class IntentValidator:
    """系统确定性：enum 校验 → signal detection（旁路）→ conflict suggestion。"""

    def __init__(self):
        self.hints: list[str] = []
        self.conflicts: list[str] = []

    def validate(self, purpose: dict, narration: str) -> None:
        intent = purpose.get("intent")
        if intent not in INTENTS:
            raise ValueError(f"intent 校验失败: {intent}，必须是 {INTENTS}")
        for pattern, hint_type in SIGNAL_PATTERNS:
            if re.search(pattern, narration, re.IGNORECASE):
                self.hints.append(hint_type)
        for hint in self.hints:
            if MATRIX.get(intent) != hint:
                self.conflicts.append(f"intent={intent} 与信号 {hint} 冲突（作者意图优先，不覆盖）")


class ScenePlanner:
    """Selection Matrix + Trigger Rules + Fallback Rules → scene type。"""

    def plan(self, purpose: dict, narration: str, validator: IntentValidator) -> str:
        # 强制入口：purpose + narration，禁止 llm.generate_scene(narration)
        intent = purpose["intent"]
        default_type = MATRIX[intent]
        hints = validator.hints
        if hints:
            preferred = hints[-1]
            if preferred in MATRIX.values():
                return preferred
        return default_type


def plan_scene(store: ArtifactStore, step_id: str = "n_001") -> dict:
    """生成 Scene IR（script v → scene，依赖边带版本）。"""
    script = store.read("script")
    if not script:
        raise RuntimeError("script 不存在")
    step = next(s for s in script["content"]["steps"] if s["id"] == step_id)

    validator = IntentValidator()
    validator.validate(step["purpose"], step["narration"])
    planner = ScenePlanner()
    scene_type = planner.plan(step["purpose"], step["narration"], validator)

    scene = SceneIR(
        type=scene_type,
        step_id=step_id,
        headline=step["purpose"]["key_message"],
        body=[{"kind": "text", "content": step["narration"]}],
    )
    scene_json = scene.model_dump()
    version = store.write("scene", scene_json,
                          generated_from=[{"artifact": "script",
                                           "version": script["version"]}])
    return {"ok": True, "version": version, "scene": scene_json,
            "selection": {"origin": "matrix", "intent": step["purpose"]["intent"],
                          "hints": validator.hints,
                          "conflicts": validator.conflicts}}
