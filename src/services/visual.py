"""Visual Direction 创作决策（M3 Phase 2）— Visual Direction Proposal。

C-031 矩阵：Visual Direction = Project + Unit 级（Style deviation 走 Proposal）。
C-036 锚点：Visual 依赖 confirmed Scene——propose 前校验 scene 锚点
（RC-2 Dependency Validation：unconfirmed_dependency → 拒绝，非生成失败）。

visual_direction 资产 = 风格方向（创作决策），不接渲染执行
（Visual Artifact Generation 是 Execution，M4 Render Pipeline）。
"""

from src.core.artifacts import ArtifactStore

VISUAL_DIRECTION_ARTIFACT = "visual_direction"

STYLE_CATALOG = [
    {"style": "tech", "desc": "技术博客风：深色 + 代码高亮 + 示意图"},
    {"style": "minimal", "desc": "极简白板风：浅色 + 大字 + 留白"},
    {"style": "academic", "desc": "学术解析风：图表 + 引用 + 严谨排版"},
    {"style": "cyber", "desc": "未来科技风：霓虹 + 动效 + 数据感"},
]


def current_direction(store: ArtifactStore) -> dict | None:
    doc = store.read(VISUAL_DIRECTION_ARTIFACT)
    return doc["content"] if doc else None


def propose_visual_direction(store: ArtifactStore) -> list[dict]:
    """候选清单（只读，不落盘）。C-036 RC-2：依赖锚点 scene 必须 confirmed。"""
    if not store.read("scene"):
        raise RuntimeError("scene 未确认——Visual Direction 依赖 confirmed Scene"
                           "（C-036），先 propose_scene 并 accept")
    return list(STYLE_CATALOG)


def apply_visual_direction(store: ArtifactStore, style: str) -> int:
    """Human accept → visual_direction 资产（风格方向生效）。"""
    entry = next((s for s in STYLE_CATALOG if s["style"] == style), None)
    if entry is None:
        raise ValueError(f"未知 style: {style}")
    return store.write(VISUAL_DIRECTION_ARTIFACT, {"style": entry["style"],
                                                   "desc": entry["desc"]})
