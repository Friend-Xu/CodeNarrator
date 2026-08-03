"""PresentationRenderer 接口 — 对齐方案书第八章。

render(scene, context) -> Artifact；renderers/html 与未来 hyperframes 平级，
替换只影响 renderers/ 目录，Scene IR 不动。
"""

from abc import ABC, abstractmethod


class PresentationRenderer(ABC):
    """Technical Presentation Renderer 基类。"""

    @abstractmethod
    def render(self, scene: dict, context: dict) -> dict:
        """Scene IR → 渲染产物（HTML/视频帧等）。context 含 design token、素材解析结果。"""
