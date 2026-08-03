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
    """知识 → 3 版 Creation Proposal（P3 Step 2：候选实体化为 Proposal）。

    会话态承载（ProposalService.create），不落资产；选中 = accept Creation
    Proposal（accept_outline_proposal → apply_outline）。payload = 审批载体
    （C-022），不叫 candidate。
    """
    knowledge = store.read("knowledge")
    if not knowledge:
        raise RuntimeError("knowledge 不存在，先 collect")

    proposals = []
    for idx, (name, note) in enumerate(STRATEGIES):
        chapters = _build_chapters(knowledge["content"], name, note, target_sec, idx + 1)
        proposals.append({
            "proposal_id": f"cr_outline_{idx:03d}",
            "type": "creation",
            "target": {"artifact_id": "outline"},
            "change_summary": f"大纲提案：{name}",
            "impact_set": ["script"],
            "payload": {
                "version_label": f"方案 {chr(65 + idx)}",
                "strategy": name,
                "note": note,
                "outline": Outline(title=knowledge["content"]["title"],
                                   total_duration_sec=target_sec,
                                   chapters=chapters).model_dump(),
            },
        })
    return proposals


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


def apply_outline(store: ArtifactStore, payload: dict) -> int:
    """Accept Creation Proposal 的副作用：outline 资产创建（知识 → outline v1）。

    阶段边界保持：accept outline ≠ generate script（Approval 不是 Pipeline Trigger）。
    """
    return store.write("outline", payload["outline"],
                       generated_from=[{"artifact": "knowledge",
                                        "version": store.current_version("knowledge")}])
