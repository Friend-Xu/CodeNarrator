"""设备渲染引擎 — 将视觉设备声明渲染为 HTML + GSAP 动画钩子。

LLM 只负责选设备 + 填数据，此引擎负责将声明转为可供章节播放器
直接使用的 HTML 片段。
"""
from src.models.visual_device import render_device as _render


def render_device(device_type: str, data: dict, step_title: str = "") -> str:
    """将单步设备声明渲染为 HTML 字符串。"""
    return _render(device_type, data, step_title)


def render_all(steps: list, theme: str = "gentleman") -> list:
    """批量渲染所有步骤的设备声明为 HTML。

    输入: [{"step_id": "...", "device": "compare", "data": {...}}, ...]
    输出: [{"step_id": "...", "device": "compare", "data": {...}, "html": "..."}, ...]
    """
    for step in steps:
        device_type = step.get("device", "statement")
        data = step.get("data", {})
        title = step.get("title", "")
        step["html"] = _render(device_type, data, title)
    return steps
