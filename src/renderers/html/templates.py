"""HTML 模板（M1 注册 4 类：statement/comparison/code/flow）。

零依赖：标准库 + 字符串模板。模板只做"结构 → 元素"映射，
样式一律来自 design token；renderer 不认识业务。
"""

from html import escape

from src.renderers.html.tokens import load_tokens


def _tokens() -> dict:
    return load_tokens()


def render_statement(scene: dict, tokens: dict | None = None) -> str:
    t = tokens or _tokens()
    body = "".join(_render_element(b, t) for b in scene.get("body", []))
    return (f"<section class='scene statement'><h2>{escape(scene.get('headline', ''))}</h2>"
            f"{body}</section>")


def render_comparison(scene: dict, tokens: dict | None = None) -> str:
    t = tokens or _tokens()
    items = "".join(
        f"<div class='col'><h3>{escape(i.get('title', ''))}</h3>"
        + "".join(f"<li>{escape(p)}</li>" for p in i.get("points", []))
        + "</div>" for i in scene.get("items", []))
    body = "".join(_render_element(b, t) for b in scene.get("body", []))
    return (f"<section class='scene comparison'><div class='cols'>{items}</div>"
            f"{body}</section>")


def render_code(scene: dict, tokens: dict | None = None) -> str:
    snippet = escape(scene.get("snippet", "") or "")
    lang = escape(scene.get("language", "") or "")
    explanation = escape(scene.get("explanation", "") or "")
    hl = scene.get("highlight", [])
    hl_html = f"<div class='highlight'>{escape(', '.join(hl))}</div>" if hl else ""
    expl_html = f"<p class='explanation'>{explanation}</p>" if explanation else ""
    return (f"<section class='scene code'><pre class='lang-{lang}'>{snippet}</pre>"
            f"{hl_html}{expl_html}</section>")


def render_flow(scene: dict, tokens: dict | None = None) -> str:
    nodes = "".join(
        f"<span class='node'>{escape(n.get('label', n.get('id', '?')))}</span>"
        for n in scene.get("nodes", []))
    return f"<section class='scene flow'><div class='flow-line'>{nodes}</div></section>"


def _render_element(el: dict, tokens: dict) -> str:
    """共享元素渲染（kind 由 Capability Registry 保证合法；reference 占位符渲染 A-001）。"""
    kind = el.get("kind")
    if kind == "text":
        return f"<p>{escape(el.get('content', ''))}</p>"
    if kind == "code":
        return f"<pre>{escape(el.get('content', ''))}</pre>"
    if kind == "concept":
        return f"<p class='concept'>{escape(el.get('content', ''))}</p>"
    if kind == "list":
        items = "".join(f"<li>{escape(x)}</li>" for x in el.get("items", []))
        return f"<ul>{items}</ul>"
    if kind == "reference":
        # 素材引用：占位符渲染（素材后补，A-001）
        return (f"<figure class='asset-placeholder' data-source='{escape(el.get('source', ''))}'>"
                f"<figcaption>[素材占位] {escape(el.get('content', ''))}</figcaption></figure>")
    return ""
