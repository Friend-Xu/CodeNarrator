"""指令语检测 — 拦截 LLM 写给自己的元指令文本泄漏到观众画面。

LLM 在 purpose / headline / 标题字段中常写出"用痛点开场""给出配置示例"
这类面向 LLM 的分镜指令。这些文本一旦被当作画面标题展示，观众看到的
就是写给 AI 的话。此模块提供统一的检测与净化。
"""

import re

# 元指令动词：以这些词开头通常是"给 LLM 看的指令"而非"给观众看的标题"
META_INSTRUCTION_VERBS = (
    "给出", "概括", "强调", "说明", "分析", "解释", "回顾", "澄清",
    "展示", "介绍", "讲解", "列举", "引入", "点明", "纠正", "汇总",
    "演示", "概述", "验证", "提醒", "详解", "提及", "总结一下", "补充",
    "用于", "用来", "旨在", "目的是",
)

# 前置修饰词：检测前先剥离，避免"具体说明"这类变体漏网
_MODIFIERS = ("具体", "主要", "重点", "详细", "简单", "简要", "快速")

_INSTRUCTION_PATTERNS = (
    re.compile(r"用.+开场|用.+结尾|用.+引入|用.+引出"),
    re.compile(r"给出.+示例|给出.+方案|给出.+建议"),
    re.compile(r"概括.+预期|概括.+成果|概括.+内容"),
    re.compile(r".+原因和解决方案|.+原因和修复方法|.+问题和解决"),
    re.compile(r".+步骤演示|.+操作演示|.+流程展示"),
    # 分镜/布局描述："表格信息图：六行六列…"、"分屏动画：左侧…"
    re.compile(r".*(信息图|示意图|截图|分镜|分屏|动画|标注|高亮|弹出).*[:：]"),
    re.compile(r"决策树[:：].*(从.+开始|是/否分支)"),
)


def looks_like_instruction(text: str) -> bool:
    """检测文本是否是指令语（面向 LLM 而非观众）。

    命中场景：以元指令动词开头、或用"用…开场"等指令句式。
    """
    if not text:
        return False
    t = text.strip().rstrip("。！？")
    if len(t) < 4:
        return False
    stripped = t
    for mod in _MODIFIERS:
        if stripped.startswith(mod):
            stripped = stripped[len(mod):]
            break
    for verb in META_INSTRUCTION_VERBS:
        if stripped.startswith(verb):
            return True
    return any(p.search(t) for p in _INSTRUCTION_PATTERNS)


def sanitize_headline(text: str, fallback: str = "") -> str:
    """净化 headline：指令语 → fallback → 保持原文。"""
    if not text:
        return fallback
    if looks_like_instruction(text):
        return fallback
    return text
