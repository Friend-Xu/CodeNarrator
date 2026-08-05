"""Intent Parser（M8-03，C-065 ②；C-083 扩展；C-086-A 意图边界）—
User Message → 结构化 AgentRequest。

v0.1 确定性规则解析（接口可替换 LLM——语言理解层位置冻结）：
- C-086-A Intent Priority Rule：Mutation 优先（存在修改可能不允许
  优先降级为查询/状态）——Mutation Verb Family 语义类别（简化/
  替换/调整三族，不无限扩关键词）→ modification_request
- "为什么/原因/解释/为何" → explanation（subject 从消息提取）
- "重新生成/重新渲染/修复/执行/生成" → action_request（动作候选，
  不执行）
- "状态/当前/概览/情况" → context_view
- 其他 → summary

modification_request **只负责分类，不负责目标定位**（target
resolution 属 Modification Resolver，避免 parser 变成巨大规则系统
→ M11）。Mutation Intent 不等于一定修改——仍走 Target Resolver →
Proposal → User Confirm（C-036 Rule 4）。

subject 提取：消息中出现 final/final_artifact/render/timeline/audio
等关键词 → 对应 artifact；无 → 空（engine 决定默认 subject）。
"""

from __future__ import annotations

import re

from src.modules.agent_review.models import AgentRequest

_SUBJECT_KEYWORDS = {
    "final": "final_artifact", "出片": "final_artifact",
    "最终": "final_artifact", "视频": "final_artifact",
    "render": "render_execution", "渲染": "render_execution",
    "timeline": "timeline", "时间线": "timeline",
    "audio": "audio_manifest", "配音": "audio_manifest",
}

_EXPLAIN_HINTS = ("为什么", "为何", "原因", "解释", "怎么回", "为什么")
_ACTION_HINTS = ("重新生成", "重新渲染", "修复", "执行", "生成一下",
                 "重做", "跑一下")
_VIEW_HINTS = ("状态", "当前", "概览", "情况", "看看", "什么情况")
# C-086-A：Mutation Verb Family——语义类别（不是关键词扩充；
# 命中任意一族 → modification_request，目标定位由 Resolver 承担）
_MUTATION_FAMILIES = {
    "simplify": ("讲简单", "简单一点", "讲浅", "降低难度", "降低门槛",
                 "太技术化", "别这么技术", "不要这么技术", "通俗",
                 "简化", "易懂", "直白", "浅一点", "简单化"),
    "replace": ("换个例子", "换个说法", "换个方式", "换一种表达",
                "重新解释", "举个例子", "举例说明", "换一个例子",
                "换个角度"),
    "adjust": ("展开一点", "展开", "压缩", "删除", "去掉", "移除",
               "调整", "缩短", "精简", "补充", "深入", "口语",
               "改写", "重写", "修改", "改一下", "调整一下",
               "缩短一点", "精简一下"),
}
_MUTATION_ALL = tuple(h for fam in _MUTATION_FAMILIES.values() for h in fam)


def parse_intent(message: str) -> AgentRequest:
    """确定性意图解析（v0.1 无 LLM；相同消息 → 相同 AgentRequest）。"""
    raw = message.strip()
    subject = ""
    for kw, aid in _SUBJECT_KEYWORDS.items():
        if kw in raw:
            subject = aid
            break
    # C-086-A：Mutation 优先路由（时间事实让位——Correction 领域独立链）
    if any(h in raw for h in _MUTATION_ALL) and not _is_time_fact(raw):
        rtype = "modification_request"
    elif any(h in raw for h in _EXPLAIN_HINTS):
        rtype = "explanation"
    elif any(h in raw for h in _ACTION_HINTS):
        rtype = "action_request"
    elif any(h in raw for h in _VIEW_HINTS):
        rtype = "context_view"
    else:
        rtype = "summary"
    return AgentRequest(request_type=rtype, subject=subject, raw=raw)


def mutation_family(raw: str) -> str | None:
    """命中的 Mutation 语义族（simplify/replace/adjust）——供 Resolver
    与 Proposal 展示操作意图；无命中 → None。"""
    for fam, hints in _MUTATION_FAMILIES.items():
        if any(h in raw for h in hints):
            return fam
    return None


def _is_time_fact(raw: str) -> bool:
    """时间事实领域（M5 Correction Flow 独立链，C-083 不抢占）：
    含 字幕/时间/时长/偏移 → 修改分类让位（保持 summary，Correction
    走前端 + New Correction 入口）。"""
    return any(k in raw for k in ("字幕", "时间", "时长", "偏移"))
