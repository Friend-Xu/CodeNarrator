"""Scene Registry + HtmlRenderer（Technical Presentation Renderer，M1 版）。

对齐方案书第八章：
- Scene Registry：SCENE_REGISTRY 注册表模式，新增类型必须注册，禁 if/elif 膨胀
- M1 只注册 4 类（statement/comparison/code/flow）；Timeline/Summary 为变体，M2 注册
- Renderer 不携带业务逻辑；Scene IR 不含布局/动画
"""

from html import escape

from src.renderers.base import PresentationRenderer
from src.renderers.html.templates import (render_code, render_comparison, render_flow,
                                          render_statement)
from src.renderers.html.tokens import load_tokens

SCENE_REGISTRY = {
    "statement": render_statement,
    "comparison": render_comparison,
    "code": render_code,
    "flow": render_flow,
}


class HtmlRenderer(PresentationRenderer):
    """Scene IR → 完整 HTML 页面（预览画布可嵌入）。"""

    def __init__(self):
        self._tokens = load_tokens()

    def render(self, scene: dict, context: dict | None = None) -> dict:
        stype = scene.get("type")
        template = SCENE_REGISTRY.get(stype)
        if template is None:
            raise ValueError(f"Scene Type 未注册: {stype!r}（注册表: {sorted(SCENE_REGISTRY)}）")
        inner = template(scene, self._tokens)
        step_id = (context or {}).get("step_id") or scene.get("step_id", "?")
        html = self._page(inner, step_id)
        return {"artifact_id": f"preview_{step_id}",
                "content": {"step_id": step_id, "html": html}}

    def _page(self, inner: str, step_id: str) -> str:
        t = self._tokens
        c = t["color"]
        return f"""<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8"><title>Scene {escape(step_id)}</title>
<style>
  body {{ margin: 0; background: {c['bg']}; color: {c['text']};
         font-family: {t['font']['family']};
         display: grid; place-items: center; min-height: 100vh; }}
  .scene {{ max-width: 820px; padding: {t['spacing']['scene']}px; border-radius: {t['radius']['scene']}px;
           background: linear-gradient(135deg, {c['bg']}, {c['bg2']}); }}
  h2 {{ font-size: {t['font']['h2']}px; margin: 0 0 16px; color: {c['accent']}; }}
  p {{ font-size: {t['font']['body']}px; line-height: 1.7; color: {c['muted']}; }}
  .cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: {t['spacing']['gap']}px; }}
  .col {{ background: {c['surface']}; border-radius: {t['radius']['col']}px; padding: {t['spacing']['col']}px; }}
  .col h3 {{ margin: 0 0 10px; color: {c['accent']}; }}
  .col li {{ list-style: none; padding: 4px 0; color: {c['muted']}; }}
  pre {{ background: {c['surface']}; padding: 18px; border-radius: {t['radius']['code']}px;
        overflow-x: auto; font-size: {t['font']['code']}px; }}
  .highlight {{ color: {c['hl']}; margin-top: 12px; font-size: 13px; }}
  .explanation {{ color: {c['muted']}; margin-top: 12px; }}
  .flow-line {{ display: flex; gap: 12px; flex-wrap: wrap; }}
  .node {{ background: {c['surface']}; padding: 10px 18px; border-radius: 10px;
          color: {c['accent']}; font-size: 18px; }}
  .asset-placeholder {{ border: 1px dashed {c['accent']}; border-radius: 10px;
                       padding: 20px; color: {c['hl']}; text-align: center; }}
  .concept {{ color: {c['accent']}; font-weight: 700; }}
</style></head><body>{inner}</body></html>"""
