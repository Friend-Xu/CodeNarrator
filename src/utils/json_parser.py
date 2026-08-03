"""LLM JSON response parser — handles markdown code blocks and noise.

支持对象与数组两种顶层结构（批量生成输出 JSON 数组）。
"""

import json
import re


def extract_json(text: str) -> str:
    """从响应中提取第一个完整的 JSON 容器（对象或数组）。

    用平衡扫描器而非贪婪正则：正确处理数组响应（`[...]` 会被
    `\\{.*\\}` 贪婪匹配破坏），并忽略容器前后的杂音文本。
    """
    m = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    if m:
        return m.group(1).strip()

    text = text.strip()
    in_str = False
    esc = False
    stack = []
    for i, c in enumerate(text):
        if esc:
            esc = False
            continue
        if c == "\\":
            esc = True
            continue
        if c == '"':
            in_str = not in_str
            continue
        if in_str:
            continue
        if c in "[{":
            stack.append(c)
        elif c in "]}":
            if stack and (
                (stack[-1] == "[" and c == "]")
                or (stack[-1] == "{" and c == "}")
            ):
                stack.pop()
                if not stack:
                    return text[: i + 1]
    return text


def parse_json(text: str):
    """解析 LLM 响应，返回 dict 或 list（失败时返回空 dict）。"""
    try:
        return json.loads(extract_json(text))
    except (json.JSONDecodeError, ValueError):
        pass
    # Try to salvage truncated JSON by closing unclosed braces/brackets
    cleaned = _repair(extract_json(text))
    try:
        return json.loads(cleaned)
    except (json.JSONDecodeError, ValueError):
        return {}


def is_truncated(text: str) -> bool:
    """检测 LLM 输出是否被 max_tokens 截断（JSON 容器未闭合）。"""
    extracted = extract_json(text)
    if not extracted:
        return True
    stack = []
    in_str = False
    esc = False
    for c in extracted:
        if esc:
            esc = False
            continue
        if c == "\\":
            esc = True
            continue
        if c == '"':
            in_str = not in_str
            continue
        if in_str:
            continue
        if c in "[{":
            stack.append(c)
        elif c in "]}":
            if stack and (
                (stack[-1] == "[" and c == "]")
                or (stack[-1] == "{" and c == "}")
            ):
                stack.pop()
    return bool(stack) or in_str


def _repair(text: str) -> str:
    """Close unclosed braces and brackets in truncated JSON.

    按打开顺序的逆序闭合（栈序），比按数量拼接更正确。
    """
    if not text:
        return text
    stack = []
    in_str = False
    esc = False
    for c in text:
        if esc:
            esc = False
            continue
        if c == "\\":
            esc = True
            continue
        if c == '"':
            in_str = not in_str
            continue
        if in_str:
            continue
        if c in "[{":
            stack.append(c)
        elif c in "]}":
            if stack and (
                (stack[-1] == "[" and c == "]")
                or (stack[-1] == "{" and c == "}")
            ):
                stack.pop()
            else:
                # 失配的闭合符，无法修复
                return text
    if text.count('"') % 2 != 0:
        text += '"'
    closers = {"[": "]", "{": "}"}
    return text + "".join(closers[c] for c in reversed(stack))
