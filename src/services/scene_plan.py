"""Scene Planning 链路（Core Service）：Intent Validator → Selection Matrix → Generator。

对齐方案书第七章（2026-08-03 冻结）：
- 强制 planner.plan(step.purpose, step.narration)，禁止从 narration 直接生成 Scene Type
- intent 是内容世界词（6 封闭词表），Scene Type 是 renderer 世界词，经 Matrix 映射，永不混用
- 触发条件不满足 → 降级优先（按 Matrix 候选顺序降复杂度，保留 intent/key_message）
- Scene Generator：schema 约束下填充，pydantic 强校验，失败带错误反馈重试
- selection_origin ∈ {declared, heuristic, llm, user}
"""

from src.core.artifacts import ArtifactStore
from src.core.models import Script
from src.core.scenes import CAPABILITY_REGISTRY, parse_scene, scene_adapter

INTENTS = ("explain", "compare", "show_impl", "show_relation", "show_evolution", "recap")

# Selection Matrix：declared intent → 默认 scene（非硬约束，signal hints 可覆盖）
MATRIX = {
    "explain": ["statement"],
    "compare": ["comparison", "statement"],  # 候选顺序 = 降级顺序
    "show_impl": ["code", "statement"],
    "show_relation": ["flow", "statement"],
    "show_evolution": ["timeline", "flow", "statement"],
    "recap": ["summary", "statement"],
}

# Signal detection（旁路，只产生 hints，不修改 intent；正式版收敛词表）
SIGNAL_PATTERNS = [
    ("vs\\.?|对比|差异|区别|哪个更好", "compare"),
    ("代码|实现|配置|命令|参数|权限设置", "show_impl"),
    ("流程|步骤|链路|顺序|管道", "show_relation"),
    ("演进|历史|变化|发展", "show_evolution"),
    ("总结|回顾|要点", "recap"),
]

# Timeline/Summary 是 Statement/Flow 的变体（方案书 M1 里程碑）：
# M1 renderer 只注册 4 类，变体降级到承载类型，M2 注册独立模板。
M1_VARIANTS = {"timeline": "flow", "summary": "statement"}

# Trigger Rules：scene type 的触发条件（不满足 → 降级）
TRIGGER_CHECKS = {
    "comparison": lambda scene: len(scene.get("items", [])) >= 2,
    "code": lambda scene: bool(scene.get("snippet")),
    "flow": lambda scene: len(scene.get("nodes", [])) >= 2,
    "timeline": lambda scene: len(scene.get("entries", [])) >= 2,
}


class IntentValidator:
    """系统确定性：enum 校验 → signal detection（旁路）→ conflict suggestion。"""

    def __init__(self):
        self.hints: list[str] = []
        self.conflicts: list[str] = []

    def validate(self, purpose: dict, narration: str) -> None:
        intent = purpose.get("intent")
        if intent not in INTENTS:
            raise ValueError(f"intent 校验失败: {intent!r}，必须是 {list(INTENTS)}")
        for pattern, hint in SIGNAL_PATTERNS:
            import re
            if re.search(pattern, narration):
                self.hints.append(hint)
        for hint in self.hints:
            if MATRIX.get(intent, ["statement"])[0] != MATRIX.get(hint, ["statement"])[0]:
                self.conflicts.append(
                    f"intent={intent} 与信号 {hint} 冲突（作者意图优先，不覆盖）")


class ScenePlanner:
    """Selection Matrix + Trigger Rules + Fallback Rules → scene type 候选。

    反模式守卫（最高级）：不接受 narration 直接生成类型；只接受 purpose + narration。
    registry：renderer 注册表（M1 = 4 类）；变体类型（timeline/summary）降级到承载类型，
    保证 planner 输出与 renderer 能力对齐——生成了的必须渲染得了。
    """

    def __init__(self, registry: set | None = None):
        self.registry = registry

    def plan(self, purpose: dict, narration: str, validator: IntentValidator) -> list[str]:
        intent = purpose["intent"]
        candidates = list(MATRIX[intent])
        for hint in validator.hints:
            hinted = MATRIX[hint]
            for t in hinted:
                if t not in candidates:
                    candidates.insert(0, t)  # signal hints 提升候选，不覆盖作者意图
        if self.registry is not None:
            mapped: list[str] = []
            for t in candidates:
                t2 = M1_VARIANTS.get(t, t)  # 变体降级：timeline→flow, summary→statement
                if t2 in self.registry and t2 not in mapped:
                    mapped.append(t2)
            return mapped
        return candidates


def _scene_prompt(step: dict, candidates: list[str], error_feedback: str = "") -> str:
    reg = {t: sorted(kinds) for t, kinds in CAPABILITY_REGISTRY.items()}
    fb = f"\n上一次输出校验失败，错误：{error_feedback}\n请修正后重试。" if error_feedback else ""
    return (
        "你是 Scene Generator。把脚本步转换为 Scene IR JSON。\n"
        f"候选类型（按优先序）：{candidates}\n"
        f"Capability Registry（类型→允许的 kind 白名单）：{reg}\n"
        "约束：只输出一个 JSON 对象；type 从候选中选；不含布局/动画字段；"
        "kind 只能 text/code/concept/list/reference；reference 的 source 指向素材条目（可 pending）。\n"
        f"step: {step}{fb}")


def generate_scene(store: ArtifactStore, llm, step: dict, candidates: list[str],
                   max_retries: int = 3) -> dict:
    """Scene Generator：schema 约束下填充，pydantic 强校验，失败带错误反馈重试。"""
    if llm is None:
        return _fallback_scene(step, candidates)
    last_err = ""
    for _ in range(max_retries):
        try:
            import json

            from src.utils.json_parser import extract_json
            resp = llm.chat(messages=[{"role": "user",
                                       "content": _scene_prompt(step, candidates, last_err)}],
                            # max_tokens=3000：code 类型要生成真实代码片段（可能数十行），
                            # 且推理型模型预算含推理过程（2026-08-04 校准）
                            system="只输出 Scene IR JSON。", max_tokens=3000)
            data = json.loads(extract_json(resp))
            scene = parse_scene(data)  # 强校验：discriminated union + extra=forbid
            return scene.model_dump()
        except Exception as e:
            last_err = str(e)
    return _fallback_scene(step, candidates)


def _fallback_scene(step: dict, candidates: list[str]) -> dict:
    """确定性 fallback：Matrix 首个候选 + 降级检查，保证生成不中断。"""
    stype = candidates[0]
    base = {"type": stype, "purpose": step["purpose"]["key_message"]}
    if stype == "code":
        base.update({"snippet": "print('hello')", "language": "python",
                     "explanation": step["narration"][:60],
                     "highlight": []})
    elif stype == "comparison":
        base.update({"items": [{"title": "方式 A", "points": [step["narration"][:30]]},
                               {"title": "方式 B", "points": ["对比要点"]}]})
    elif stype == "flow":
        base.update({"nodes": [{"id": "a", "label": "起点"}, {"id": "b", "label": "终点"}],
                     "edges": [{"from": "a", "to": "b", "label": "过程"}]})
    elif stype == "timeline":
        base.update({"entries": [{"at": "v1", "label": "起点"}, {"at": "v2", "label": "变化"}]})
    elif stype == "summary":
        base.update({"points": [step["narration"][:30], "要点二", "要点三"]})
    else:
        base.update({"headline": step["purpose"]["key_message"],
                     "body": [{"kind": "text", "content": step["narration"]}]})
    return parse_scene(base).model_dump()


def generate_scene_candidate(store: ArtifactStore, llm, step_id: str) -> dict:
    """Scene 候选生成（C-027：AI 只产候选，不直写资产）。

    强制入口：planner.plan(step.purpose, step.narration) → Generator。
    禁止 llm.generate_scene(narration)（Anti-pattern 最高级）。
    不落盘——scene 资产创建经 Proposal → Human accept（M3 Phase 1 治理）。
    """
    script = store.read("script")
    if not script:
        raise RuntimeError("script 不存在，先 write_script")
    s = Script.model_validate(script["content"])
    step = next((st for ch in s.chapters for st in ch.steps if st.id == step_id), None)
    if step is None:
        raise KeyError(f"step 不存在: {step_id}")

    purpose = step.purpose.model_dump()
    validator = IntentValidator()
    validator.validate(purpose, step.narration)

    from src.renderers.html.registry import SCENE_REGISTRY
    planner = ScenePlanner(registry=set(SCENE_REGISTRY))  # 输出与 renderer 能力对齐
    candidates = planner.plan(purpose, step.narration, validator)

    scene_data = generate_scene(store, llm, step.model_dump(), candidates)
    return {"candidate": scene_data, "step_id": step_id,
            "selection": {"origin": "declared" if not validator.hints else "heuristic",
                          "intent": purpose["intent"],
                          "candidates": candidates,
                          "hints": validator.hints,
                          "conflicts": validator.conflicts}}


def apply_scene(store: ArtifactStore, candidate: dict, proposal_id: str) -> int:
    """Scene 创建 apply handler（M3 Phase 1：Human accept 后落资产）。

    scene 是单资产（每 step 生成覆盖，与 M1 现状一致）——覆盖合法，
    但每次生成都经 Proposal → Human accept（创建路径无直写）。
    溯源：generated_from 边携带 step_id（C-035：场景属于哪一步可查）；
    step_id 解析 = 提案 target 优先，兜底 proposal_id 约定 cr_scene_<step_id>。

    M4-02（C-042）：scene_plan handoff 提案（payload.scene_id）→
    per-step 资产 scene_<step_id>（命名对齐 audio_n_001 约定）；
    M1 script step 提案 → 单资产 "scene"（覆盖，行为不变）。
    script 资产边可选：M1 工作区有 script 资产 → 带边；模块管线
    工作区 script 是 planning/script.json 文件（无资产）→ 无 script 边，
    C-036 锚点由 manifest 注册时的 scene 边承载。
    """
    script = store.read("script")
    edges = []
    if script:
        edge = {"artifact": "script", "version": script["version"]}
        step_id = _scene_step_id(store, proposal_id)
        if step_id:
            edge["step_id"] = step_id
        edges.append(edge)
    asset_id = _scene_asset_id(store, proposal_id)
    return store.write(asset_id, candidate, generated_from=edges)


def _scene_asset_id(store: ArtifactStore, proposal_id: str) -> str:
    """提案 payload.scene_id → per-step 资产；否则 M1 单资产 "scene"。"""
    from src.services.proposal import ProposalService
    try:
        prop = ProposalService(str(store.root)).get(proposal_id)
        sid = prop.get("payload", {}).get("scene_id")
        if sid:
            return f"scene_{sid}"
    except KeyError:
        pass
    return "scene"


def _scene_step_id(store: ArtifactStore, proposal_id: str) -> str | None:
    """提案 target 解析 step_id；提案不存在 → 兜底解析约定格式 cr_scene_<step_id>。"""
    from src.services.proposal import ProposalService
    try:
        prop = ProposalService(str(store.root)).get(proposal_id)
        if prop.get("target", {}).get("step_id"):
            return prop["target"]["step_id"]
    except KeyError:
        pass
    parts = proposal_id.split("_")
    if parts[:2] == ["cr", "scene"] and len(parts) > 2:
        return "_".join(parts[2:])
    return None
