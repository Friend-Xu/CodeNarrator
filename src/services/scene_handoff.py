"""Scene Handoff（M4-02，C-042）— scene_plan step → Scene Proposal。

Bridge：scene_plan（生成候选，非 Artifact）→ M3 Decision Governance。
方向固定：Decision Layer → Artifact Layer → Render Layer，不可倒置。

确定性映射（无 LLM、无评分）：
  scene_plan step.type（text/diagram/code）→ SceneIR 六类候选；
  code 无代码原文 → 降级 statement（不虚构 snippet，NO_INVENTED_CONTENT）。

decision_origin="system_default"（C-030）：系统对生成候选的确定性桥接，
不是 AI 选择、不是 user_selected；accept 仍走 human 决策（C-037）。
"""

from __future__ import annotations

from pathlib import Path

from src.core.artifacts import ArtifactStore
from src.core.scenes import parse_scene

# scene_plan step.type → SceneIR 类型（确定性映射；code 无原文降级 statement）
PLAN_TYPE_TO_SCENEIR = {
    "text": "statement",
    "diagram": "flow",
    "code": "statement",
}

PLAN_FILE = "scenes/scene_plan.json"
SCRIPT_FILE = "planning/script.json"


def propose_scene_from_plan(store: ArtifactStore, step_id: str,
                            preset=None) -> dict:
    """scene_plan step → SceneIR 候选 + Proposal payload（不落资产，C-027）。

    preset（可选）: CreativePreset——visual_direction 快照注入 payload
    （审批载体信息；scene 资产不存视觉字段——SceneIR extra="forbid"，
    渲染方向由 preset 单一来源解析）。

    返回 {proposal_id, payload}；payload = {scene, selection, scene_id,
    description, visual_direction}。
    """
    plan = _read_plan(store)
    step = next((s for ch in plan.get("chapters", []) for s in ch.get("steps", [])
                 if s.get("step_id") == step_id), None)
    if step is None:
        raise KeyError(f"scene_plan 无 step: {step_id}")

    narration = _narration_for(store, step.get("narration_ref", ""))
    candidate = _map_to_sceneir(step, narration)
    selection = {
        "origin": "system_default",
        "plan_type": step.get("type", "text"),
        "scene_type": candidate["type"],
        "mapping": dict(PLAN_TYPE_TO_SCENEIR),
    }
    payload = {
        "scene": candidate,
        "selection": selection,
        "scene_id": step_id,
        "description": step.get("title", ""),
        "visual_direction": preset.visual_direction.model_dump() if preset else {},
    }
    return {"proposal_id": f"cr_scene_{step_id}", "payload": payload}


def confirmed_scene(store: ArtifactStore, step_id: str) -> dict | None:
    """M4-02 锚点查询：step 的 confirmed scene 资产（scene_<step_id>）。"""
    return store.read(f"scene_{step_id}")


def _map_to_sceneir(step: dict, narration: str) -> dict:
    """scene_plan step → SceneIR（parse_scene 强校验）。"""
    plan_type = step.get("type", "text")
    title = (step.get("title") or "").strip()
    body_text = narration or title
    if plan_type == "diagram":
        base = {
            "type": "flow", "purpose": title[:60],
            "nodes": [{"id": "start", "label": title[:30]},
                      {"id": "end", "label": "完成"}],
            "edges": [{"from": "start", "to": "end",
                       "label": body_text[:40]}],
        }
    else:  # text / code（code 无 snippet 不虚构 → statement）
        base = {
            "type": "statement", "purpose": title[:60],
            "headline": title[:60],
            "body": [{"kind": "text", "content": body_text}],
        }
    return parse_scene(base).model_dump()


def _read_plan(store: ArtifactStore) -> dict:
    from src.utils.file_io import read_json
    p = Path(store.root) / PLAN_FILE
    if not p.exists():
        raise RuntimeError(f"{PLAN_FILE} 不存在——先运行剧本段（script create）")
    return read_json(str(p))


def _narration_for(store: ArtifactStore, narration_ref: str) -> str:
    """narration_ref → script.json 的 narration 文本（无引用 → 空）。"""
    from src.utils.file_io import read_json
    if not narration_ref:
        return ""
    p = Path(store.root) / SCRIPT_FILE
    if not p.exists():
        return ""
    try:
        data = read_json(str(p))
        for sec in data.get("sections", []):
            for n in sec.get("narration", []):
                if n.get("id") == narration_ref:
                    return n.get("text", "")
    except Exception:
        return ""
    return ""
