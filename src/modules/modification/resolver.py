"""Target Resolver（C-083 修正 1/3）— 修改目标定位，独立于意图分类。

第一版 Target Scope 限定 Chapter / Scene / NarrativeUnit 三层；
确定性匹配（无 LLM、无 embedding/retrieval）：
- 章定位：消息中的 "第X章" / 英文 token 匹配章节标题
- 场景定位：英文 token / 关键词匹配 scene_plan step 标题
- 叙事块定位：token 匹配 script.json narration 文本
无匹配 → 返回候选目标列表（top N）由用户在 UI 选择。

数据源（新链 planning artifacts）：
- project_ir.json：chapters（id/title/nodes）
- scene_plan.json：chapters[].steps（step_id/title/narration_ref）
- script.json：sections[].narration（id/text）——NarrativeUnit 层
"""

from __future__ import annotations

import re

from src.utils.file_io import read_json

from .models import ModificationTarget


def _read(workspace_dir: str, rel: str):
    from pathlib import Path
    p = Path(workspace_dir) / rel
    return read_json(str(p)) if p.exists() else None


_CN_DIGITS = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
              "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def _cn_numeral_to_int(text: str) -> int | None:
    """中文数字 → 整数（一~九十九；含 十/十一/二十/二十三 形态）。非数字 → None。"""
    if not text:
        return None
    if "十" not in text:
        return _CN_DIGITS.get(text)
    head, _, tail = text.partition("十")
    tens = _CN_DIGITS.get(head, 1) if head else 1  # "十" 无头 = 10；"二十" = 20
    ones = _CN_DIGITS.get(tail, 0) if tail else 0
    return tens * 10 + ones


def _tokens(raw: str) -> list[str]:
    """目标关键词：英文 token + 中文"第X章"章号（阿拉伯/中文数字均可）。"""
    toks = [t for t in re.findall(r"[A-Za-z][A-Za-z0-9_.-]*", raw) if len(t) >= 2]
    m = re.search(r"第\s*([0-9零一二两三四五六七八九十]+)\s*章", raw)
    if m:
        num = m.group(1)
        n = int(num) if num.isdigit() else _cn_numeral_to_int(num)
        if n is not None and 1 <= n <= 99:
            toks.append(f"ch_{n:02d}")
    return [t.lower() for t in toks]


def _match(text: str, toks: list[str]) -> bool:
    t = text.lower()
    return any(tok in t for tok in toks)


def _chapter_candidates(workspace_dir: str, toks: list[str]) -> list[ModificationTarget]:
    ir = _read(workspace_dir, "planning/project_ir.json")
    out = []
    if ir:
        for ch in ir.get("chapters", []):
            if _match(f"{ch.get('id', '')} {ch.get('title', '')}", toks):
                out.append(ModificationTarget(level="chapter", ref=ch["id"],
                                              label=ch.get("title", ch["id"])))
    return out


def _scene_candidates(workspace_dir: str, toks: list[str]) -> list[ModificationTarget]:
    plan = _read(workspace_dir, "scenes/scene_plan.json")
    out = []
    if plan:
        for ch in plan.get("chapters", []):
            for s in ch.get("steps", []):
                if _match(f"{s.get('step_id', '')} {s.get('title', '')}", toks):
                    out.append(ModificationTarget(level="scene", ref=s["step_id"],
                                                  label=s.get("title", s["step_id"])))
    return out


def _unit_candidates(workspace_dir: str, toks: list[str]) -> list[ModificationTarget]:
    script = _read(workspace_dir, "planning/script.json")
    out = []
    if script:
        for sec in script.get("sections", []):
            for n in sec.get("narration", []):
                if _match(n.get("text", ""), toks):
                    out.append(ModificationTarget(level="narrative_unit",
                                                  ref=n.get("id", ""),
                                                  label=n.get("text", "")[:40]))
    return out


def resolve_target(workspace_dir: str, raw_text: str) -> dict:
    """raw_text → 目标解析结果。

    返回 {"target": ModificationTarget | None, "candidates": [...],
          "unresolved": bool}——unresolved=True 时 UI 展示 candidates 让用户选。
    优先级：narrative_unit → scene → chapter（最精确层优先）。
    """
    toks = _tokens(raw_text)
    if not toks:
        return {"target": None, "candidates": [], "unresolved": True}

    units = _unit_candidates(workspace_dir, toks)
    scenes = _scene_candidates(workspace_dir, toks)
    chapters = _chapter_candidates(workspace_dir, toks)

    pool = units or scenes or chapters
    if not pool:
        return {"target": None, "candidates": [], "unresolved": True}
    target = pool[0]
    candidates = [t.model_dump() for t in (scenes or chapters or units)][:5]
    return {"target": target.model_dump(), "candidates": candidates,
            "unresolved": False}
