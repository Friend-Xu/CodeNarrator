"""Design Token 加载（renderer 私有静态配置，不是产品功能）。

无主题系统、无运行时换肤；一个 JSON：font/spacing/color/radius/motion。
"""

import json
from pathlib import Path

_DEFAULT_TOKENS = {
    "font": {"family": "'Segoe UI', 'Microsoft YaHei', sans-serif",
             "h2": 30, "body": 16, "code": 15},
    "spacing": {"scene": 48, "col": 18, "gap": 20},
    "color": {"bg": "#11152a", "bg2": "#272352", "accent": "#9da9ff",
              "text": "#ffffff", "muted": "#d9ddf5", "hl": "#ffd479",
              "surface": "rgba(255,255,255,.07)"},
    "radius": {"scene": 18, "col": 12, "code": 10},
    "motion": {"transition": "all .2s ease"},
}

TOKEN_PATH = Path(__file__).resolve().parent / "design_token.json"


def load_tokens() -> dict:
    """加载 design_token.json；文件不存在 → 默认 token（renderer 可独立运行）。"""
    if TOKEN_PATH.exists():
        try:
            return json.loads(TOKEN_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return _DEFAULT_TOKENS
