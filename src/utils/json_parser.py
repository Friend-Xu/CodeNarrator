"""LLM JSON response parser — handles markdown code blocks and noise."""

import json, re

def extract_json(text: str) -> str:
    m = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    if m:
        return m.group(1).strip()
    m = re.search(r"\{.*\}", text, re.DOTALL)
    return m.group(0).strip() if m else text.strip()

def parse_json(text: str) -> dict:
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


def _repair(text: str) -> str:
    """Close unclosed braces and brackets in truncated JSON."""
    if not text:
        return text
    open_braces = text.count("{") - text.count("}")
    open_brackets = text.count("[") - text.count("]")
    if text.count('"') % 2 != 0:
        text += '"'
    text += "]" * open_brackets + "}" * open_braces
    return text
