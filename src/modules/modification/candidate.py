"""候选生成（C-083）— LLM 改写 narration 文本，只产候选不落盘（A-007 语义）。

失败 → fallback 原文本（不产候选、不改内容）；approved 前候选不成为系统事实。
"""

from __future__ import annotations

import re

from src.utils.file_io import read_json

from .models import ModificationTarget

_OPERATIONS = [
    (("讲浅", "简单", "简化", "通俗", "易懂", "浅一点"), "simplify_narrative"),
    (("缩短", "精简", "压缩"), "shorten"),
    (("展开", "详细", "深入", "补充", "增加"), "expand"),
    (("删除", "去掉", "移除"), "remove"),
    (("口语", "自然", "换一种表达", "改写", "调整"), "rewrite"),
]


def operation_for(raw_text: str) -> str:
    for kws, op in _OPERATIONS:
        if any(k in raw_text for k in kws):
            return op
    return "rewrite"


def _narration_blocks(workspace_dir: str, target: ModificationTarget) -> list[dict]:
    """目标 → narration 块集合（chapter/scene 展开到 narration_ref）。"""
    script = read_json(f"{workspace_dir}/planning/script.json")
    blocks = {n["id"]: n for sec in script["sections"] for n in sec["narration"]}
    if target.level == "narrative_unit":
        return [blocks[target.ref]] if target.ref in blocks else []
    # chapter/scene：经 scene_plan narration_ref 定位
    plan = read_json(f"{workspace_dir}/scenes/scene_plan.json")
    refs = []
    for ch in plan.get("chapters", []):
        if target.level == "chapter" and ch.get("id") != target.ref:
            continue
        for s in ch.get("steps", []):
            if target.level == "scene" and s.get("step_id") != target.ref:
                continue
            if s.get("narration_ref"):
                refs.append(s["narration_ref"])
    return [blocks[r] for r in refs if r in blocks]


def generate_candidates(llm, workspace_dir: str, target: ModificationTarget,
                        raw_text: str) -> dict[str, str]:
    """LLM 逐块改写 narration → {narration_id: new_text}。

    llm 为 None（无 key）→ fallback 原文本（确定性，不中断）。
    """
    blocks = _narration_blocks(workspace_dir, target)
    out: dict[str, str] = {}
    op = operation_for(raw_text)
    for b in blocks:
        new_text = _rewrite(llm, b["text"], raw_text, op)
        out[b["id"]] = new_text if new_text else b["text"]
    return out


def _rewrite(llm, current: str, intent: str, op: str) -> str | None:
    """单块改写（LLM 只产文本；解析失败/回声返回 None → fallback 原文本）。

    候选有效性校验（确定性，防垃圾候选进入 Proposal——候选是生产输入）：
    - 空 / 等于原文本 → 失败
    - 含任务描述回声（"原旁白"/"用户意图"/"rewrite"/"user intent"/
      "改写为"/"根据用户"）→ 失败
    - 输出明显长于原文（回声通常超长，1.8 倍以上）→ 失败
    """
    if llm is None:
        return None
    try:
        resp = llm.chat(
            messages=[{"role": "user", "content":
                       f"用户意图：{intent}\n原旁白：{current}\n"
                       f"改写后的旁白："}],
            system=("你是技术视频口播改写助手。示例：用户意图\"更口语化\"，"
                    "原旁白\"该组件通过依赖注入实现模块解耦。\"，改写"
                    "\"这个组件靠依赖注入把模块拆开了。\"\n"
                    "输出规则：只输出改写后的旁白文本本身，禁止输出任何"
                    "其他内容。"),
            max_tokens=600)
        text = str(resp).strip()
        low = text.lower()
        if not text or text in ("", "None", current):
            return None
        if any(k in text for k in ("原旁白", "用户意图", "改写为", "根据用户")):
            return None
        if any(k in low for k in ("rewrite", "user intent", "narration", "given")):
            return None
        if len(text) > len(current) * 1.8:
            return None
        return text[:2000]
    except Exception:
        return None
