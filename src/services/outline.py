"""大纲提案（Core Service）：3 版提案 + 时长预算 — 对齐 UserWorkflow 3.3 / 方案书 M2。

3 版由人选择/修改（Creation Proposal）；每章一个叙事单位（开场/展开/转折/收束）；
时长预算分配到章（字数→秒数，密度控制）。
"""

from src.core.artifacts import ArtifactStore
from src.core.models import Outline, OutlineChapter

STRATEGIES = [
    ("由浅入深", "按概念复杂度递进，先基础后进阶"),
    ("按场景", "按真实使用场景组织章节，贴近任务"),
    ("按痛点", "按常见问题/痛点组织，先解决问题再补概念"),
]


def propose_outlines(store: ArtifactStore, llm=None, target_sec: int = 300) -> list[dict]:
    """知识 → 3 版大纲提案（每个生成 outline.json 独立版本？不——提案是会话态）。

    M1 决策（Runtime 5.2）：Proposal 会话内存在，不落资产。spike 演示返回 3 版，
    UI 以 ProposalCard 呈现；选中后写入 outline.json。
    """
    knowledge = store.read("knowledge")
    if not knowledge:
        raise RuntimeError("knowledge 不存在，先 collect")

    outlines = []
    for idx, (name, note) in enumerate(STRATEGIES):
        chapters = _build_chapters(knowledge["content"], name, note, target_sec, idx + 1)
        outlines.append({
            "version_label": f"方案 {chr(65 + idx)}",
            "strategy": name,
            "note": note,
            "outline": Outline(title=knowledge["content"]["title"],
                               total_duration_sec=target_sec, chapters=chapters).model_dump(),
        })
    return outlines


def _build_chapters(knowledge: dict, strategy: str, note: str, target_sec: int, idx: int) -> list[OutlineChapter]:
    """确定性章节骨架（LLM 可用时后续增强）；保证 3 版结构可区分、时长守恒。"""
    title = knowledge.get("title", "未命名")
    if strategy == "按场景":
        names = [f"{title}：场景一", f"{title}：场景二", f"{title}：收束"]
        purps = ["上手即用", "进阶用法", "回顾与行动指引"]
    elif strategy == "按痛点":
        names = [f"{title}：常见坑", f"{title}：避坑指南", f"{title}：收束"]
        purps = ["先解决最痛的", "系统补概念", "回顾与行动指引"]
    else:
        names = [f"{title}：基础概念", f"{title}：核心用法", f"{title}：收束"]
        purps = ["建立认知", "掌握核心", "回顾与行动指引"]

    n = 3
    per = target_sec // n
    return [OutlineChapter(id=f"ch_0{idx}{i}", title=names[i], purpose=purps[i],
                           duration_sec=per if i < n - 1 else target_sec - per * (n - 1))
            for i in range(n)]


def select_outline(store: ArtifactStore, outline: dict) -> int:
    """用户确认大纲 → outline.json（Proposal 确认后的落盘）。"""
    return store.write("outline", outline,
                       generated_from=[{"artifact": "knowledge",
                                        "version": store.current_version("knowledge")}])
