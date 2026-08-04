"""Scene Revision（M3 Phase 1）— C-032 Correction Capability Contract 落地。

R1 Targetable — {artifact_id:"scene", step_id, field:"body"|"scene_type"}（C-022 复用）
R2 Candidate  — 单候选 + old/new 对照（C-032：不要求多候选）
R3 Two-phase  — propose → apply（ProposalService 承载）
R4 Propagation— scene v+1 → 下游单跳 stale（generated_from 机制，不级联）
R5 Reviewable — scene diff（type/body 结构对比，Decision Primitive）

scene_type 修订的 apply = 确定性骨架重建（保留 step 的 purpose/key_message/
narration——类型变更表达方式，内容信息从 script step 重建，不丢信息）。
"""

from src.core.artifacts import ArtifactStore
from src.core.models import RevisionCandidate, RevisionValidation
from src.utils.llm_text import DEFENSE_MARKERS, rewrite_with_guard

_SCENE_MARKERS = DEFENSE_MARKERS + ("Scene 修订助手", "候选场景")
_ALLOWED_KINDS = ("text", "code", "concept", "list", "reference")


def _find_scene(store: ArtifactStore, step_id: str | None = None) -> dict:
    """M4-02：step_id 有 per-step 资产 scene_<step_id> → 读它；否则 M1 单 "scene"。"""
    if step_id:
        doc = store.read(f"scene_{step_id}")
        if doc:
            return doc
    doc = store.read("scene")
    if not doc:
        raise RuntimeError("scene 不存在，先 propose_scene 并确认")
    return doc


def _scene_step(store: ArtifactStore, step_id: str) -> dict:
    """step 上下文：script step（M1）优先；scene_plan step（M4-02）兜底。

    scene_plan step 无 purpose dict——合成 {intent: explain, key_message:
    title}（bridge 语义，供骨架重建/修订 prompt 使用）。
    """
    sc = store.read("script")
    if sc:
        from src.core.models import Script
        s = Script.model_validate(sc["content"])
        for ch in s.chapters:
            for st in ch.steps:
                if st.id == step_id:
                    return st.model_dump()
    from src.utils.file_io import read_json
    from pathlib import Path
    plan_path = Path(store.root) / "scenes" / "scene_plan.json"
    if plan_path.exists():
        plan = read_json(str(plan_path))
        for ch in plan.get("chapters", []):
            for st in ch.get("steps", []):
                if st.get("step_id") == step_id:
                    narration = ""
                    script_path = Path(store.root) / "planning" / "script.json"
                    if script_path.exists():
                        sdata = read_json(str(script_path))
                        for sec in sdata.get("sections", []):
                            for n in sec.get("narration", []):
                                if n.get("id") == st.get("narration_ref"):
                                    narration = n.get("text", "")
                    return {"id": step_id,
                            "purpose": {"intent": "explain",
                                        "key_message": (st.get("title") or "")[:60]},
                            "narration": narration}
    raise KeyError(f"step 不存在: {step_id}")


def validate_scene_candidate(old, new, field: str) -> RevisionValidation:
    """确定性校验：body 结构合法 / scene_type 合法（约束体系层级 2）。"""
    if field == "body":
        kinds = [b.get("kind") for b in new] if isinstance(new, list) else []
        ok = all(k in _ALLOWED_KINDS for k in kinds) and len(new) > 0
        return RevisionValidation(
            entity_integrity="pass", numeric_integrity="pass",
            length_check="pass",
            style_check="warn" if not ok else "pass")
    # scene_type：必须是 renderer 已注册类型（生成了的必须渲染得了）
    from src.renderers.html.registry import SCENE_REGISTRY
    ok = new in set(SCENE_REGISTRY)
    return RevisionValidation(
        entity_integrity="pass", numeric_integrity="pass",
        length_check="pass",
        style_check="warn" if not ok else "pass")


def _body_prompt(scene: dict, step: dict, intent: str) -> list[str]:
    return [f"当前 Scene：{scene}\nStep：{step}\n用户意图：{intent}\n"
            "改写 Scene body 的内容元素（kind 只能 text/code/concept/list/"
            "reference），输出 JSON 数组，不要改结构类型。"]


def _type_prompt(scene: dict, step: dict, intent: str, candidates: list[str]) -> list[str]:
    return [f"当前 Scene：{scene}\nStep：{step}\n用户意图：{intent}\n"
            f"候选类型：{candidates}\n只输出一个新 scene type（从候选中选）。"]


class SceneBodyRevisionProvider:
    """scene 的 body 字段修订候选（R2 Candidate，单候选 + old/new 对照）。

    body 是结构数据（list）——old/new 以 JSON 字符串承载（RevisionCandidate
    契约 str），apply 时解析回结构（R5 Reviewable：JSON 文本对照）。
    """

    kind = ("scene", "body")

    def __init__(self, store: ArtifactStore, llm):
        self._store = store
        self._llm = llm

    def generate(self, step_id: str, intent: str) -> dict:
        import json

        scene = _find_scene(self._store, step_id)["content"]
        old = scene.get("body", [])
        old_s = json.dumps(old, ensure_ascii=False)
        step = _scene_step(self._store, step_id)
        if self._llm is None:
            return {"candidate": RevisionCandidate(old_value=old_s, new_value=old_s),
                    "validation": validate_scene_candidate(old, old, "body"),
                    "warning": "模板模式（LLM 不可用），候选=原文"}
        from src.utils.json_parser import extract_json
        raw = rewrite_with_guard(
            self._llm, system="只输出 Scene body JSON 数组。", fallback=old_s,
            markers=_SCENE_MARKERS,
            prompts=_body_prompt(scene, step, intent))
        try:
            new = json.loads(extract_json(raw))
        except Exception:
            return {"candidate": RevisionCandidate(old_value=old_s, new_value=old_s),
                    "validation": validate_scene_candidate(old, old, "body"),
                    "warning": "候选解析失败，保持原文"}
        validation = validate_scene_candidate(old, new, "body")
        if validation.style_check == "warn":
            return {"error": "Scene body 候选校验未通过（kind 非法或为空），已拒绝产出"}
        return {"candidate": RevisionCandidate(old_value=old_s,
                                               new_value=json.dumps(new, ensure_ascii=False)),
                "validation": validation}


class SceneTypeRevisionProvider:
    """scene 的 scene_type 字段修订候选（R2 Candidate）。"""

    kind = ("scene", "scene_type")

    def __init__(self, store: ArtifactStore, llm):
        self._store = store
        self._llm = llm

    def generate(self, step_id: str, intent: str) -> dict:
        from src.renderers.html.registry import SCENE_REGISTRY
        candidates = list(SCENE_REGISTRY)
        scene = _find_scene(self._store, step_id)["content"]
        old = scene.get("type", "")
        step = _scene_step(self._store, step_id)
        if self._llm is None:
            return {"candidate": RevisionCandidate(old_value=old, new_value=old),
                    "validation": validate_scene_candidate(old, old, "scene_type"),
                    "warning": "模板模式（LLM 不可用），候选=原文"}
        raw = rewrite_with_guard(
            self._llm, system="只输出一个 scene type 单词。", fallback=old,
            markers=_SCENE_MARKERS,
            prompts=_type_prompt(scene, step, intent, candidates))
        new = raw.strip().strip('"').strip("'")
        validation = validate_scene_candidate(old, new, "scene_type")
        if validation.style_check == "warn":
            return {"error": f"Scene type 候选非法（{new!r}），已拒绝产出"}
        if new == old:
            return {"candidate": RevisionCandidate(old_value=old, new_value=old),
                    "validation": validation, "warning": "类型未变化，保持原文"}
        return {"candidate": RevisionCandidate(old_value=old, new_value=new),
                "validation": validation}


def apply_scene_revision(store: ArtifactStore, step_id: str, field: str,
                         new_value) -> int:
    """Scene 修订 apply handler（R3 受控应用，R4 单跳传播）。

    generated_from 保持 script 版本（语义来源不变——修订是字段更新，
    决策来源经 proposal_id 回溯，C-035）。
    """
    import json

    doc = _find_scene(store, step_id)
    content = dict(doc["content"])
    if field == "body":
        if isinstance(new_value, str):  # 候选以 JSON 字符串承载（R2 契约）
            try:
                new_value = json.loads(new_value)
            except json.JSONDecodeError:
                raise ValueError("body 候选不是合法 JSON 数组")
        content["body"] = new_value
    elif field == "scene_type":
        from src.services.scene_plan import _fallback_scene
        step = _scene_step(store, step_id)
        content = _fallback_scene(step, [new_value])  # 骨架重建，保留 step 信息
    else:
        raise ValueError(f"scene 不支持修订字段: {field}")
    sc = store.read("script")
    edges = [{"artifact": "script", "version": sc["version"]}] if sc else []
    asset_id = f"scene_{step_id}" if store.read(f"scene_{step_id}") else "scene"
    return store.write(asset_id, content, generated_from=edges)
