"""Technical Presentation Renderer（spike 版）：Scene IR → 最小 HTML。

对齐：方案书第八章——Scene Registry（M1 注册 4 类）、renderer 不携带业务逻辑、
Scene IR 不承载布局/动画（布局是 renderer 的事）。零依赖：标准库 + 字符串模板。
"""

from html import escape

from spike_m1.core.artifacts import ArtifactStore

SCENE_REGISTRY = {
    "statement": lambda s: _statement(s),
    "comparison": lambda s: _comparison(s),
    "code": lambda s: _code(s),
    "flow": lambda s: _flow(s),
}


def _statement(scene: dict) -> str:
    body = "".join(f"<p>{escape(b['content'])}</p>" for b in scene.get("body", []))
    return f"<section class='scene statement'><h2>{escape(scene.get('headline', ''))}</h2>{body}</section>"


def _comparison(scene: dict) -> str:
    items = "".join(
        f"<div class='col'><h3>{escape(i.get('title', ''))}</h3>"
        + "".join(f"<li>{escape(p)}</li>" for p in i.get("points", []))
        + "</div>" for i in scene.get("items", []))
    return f"<section class='scene comparison'><div class='cols'>{items}</div></section>"


def _code(scene: dict) -> str:
    snippet = escape(scene.get("code", "") or "")
    lang = escape(scene.get("language", "") or "")
    hl = scene.get("highlight", [])
    hl_html = f"<div class='highlight'>高亮: {escape(', '.join(hl))}</div>" if hl else ""
    return (f"<section class='scene code'><pre class='lang-{lang}'>{snippet}</pre>"
            f"{hl_html}</section>")


def _flow(scene: dict) -> str:
    nodes = " → ".join(escape(n.get("label", n.get("id", "?"))) for n in scene.get("nodes", []))
    return f"<section class='scene flow'><h2>{escape(scene.get('headline', ''))}</h2><p class='flow-line'>{nodes}</p></section>"


def render_scene(store: ArtifactStore, step_id: str = "n_001") -> dict:
    """scene.json → previews/scene_<step_id>_v<version>.html（渲染产物，依赖边带版本）。"""
    scene = store.read("scene")
    if not scene:
        raise RuntimeError("scene 不存在")

    renderer = SCENE_REGISTRY.get(scene["content"]["type"])
    if renderer is None:
        raise ValueError(f"Scene Type 未注册: {scene['content']['type']}")
    inner = renderer(scene["content"])

    html = f"""<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8">
<title>Scene {escape(scene['content'].get('step_id', ''))}</title>
<style>
  body {{ margin: 0; background: #11152a; color: #fff; font-family: 'Segoe UI', sans-serif;
         display: grid; place-items: center; min-height: 100vh; }}
  .scene {{ max-width: 820px; padding: 48px; border-radius: 18px;
           background: linear-gradient(135deg, #11152a, #272352); }}
  h2 {{ font-size: 30px; margin: 0 0 16px; }}
  .cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
  .col {{ background: rgba(255,255,255,.07); border-radius: 12px; padding: 18px; }}
  .col h3 {{ margin: 0 0 10px; color: #9da9ff; }}
  .col li {{ list-style: none; padding: 4px 0; color: #d9ddf5; }}
  pre {{ background: rgba(255,255,255,.08); padding: 18px; border-radius: 10px;
        overflow-x: auto; font-size: 15px; }}
  .highlight {{ color: #ffd479; margin-top: 12px; font-size: 13px; }}
  .flow-line {{ font-size: 22px; color: #9da9ff; letter-spacing: 2px; }}
</style></head><body>{inner}</body></html>"""

    version = store.write("preview", {"step_id": step_id, "html": html},
                          generated_from=[{"artifact": "scene", "version": scene["version"]}])
    return {"ok": True, "version": version, "path": f"previews/scene_{step_id}_v{version}.html"}
