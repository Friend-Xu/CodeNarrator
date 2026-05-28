import html
import os
from pathlib import Path

from src.models.presentation import PresentationIR, resolve_style
from src.models.scenes import Scene, EvidenceRef
from src.config import OUTPUT_DIR

_DIR = Path(__file__).parent
with open(_DIR / "style.css", encoding="utf-8") as f:
    CSS = f.read()
with open(_DIR / "script.js", encoding="utf-8") as f:
    JS = f.read()


def _render_evidence(ref):
    p = []
    p.append(f"<div class='evidence-item'>")
    p.append(f"  <span class='evidence-file'>{html.escape(ref.file_path)}</span>")
    if ref.description:
        p.append(f"  <span class='evidence-description'>{html.escape(ref.description)}</span>")
    if ref.highlight_lines:
        p.append(f"  <span class='evidence-lines'>Lines: {ref.highlight_lines}</span>")
    p.append("</div>")
    return chr(10).join(p)

def _render_visual(visual):
    if visual is None:
        return "<div class='visual-placeholder'>No visual</div>"
    vtype = visual.get("type", "text")
    if vtype == "code" and "file" in visual:
        lines_val = visual.get("highlight_lines", [])
        lines_str = f" (lines: {lines_val})" if lines_val else ""
        return f"<div class='visual-code'>Code: {html.escape(visual['file'])}{lines_str}</div>"
    if vtype == "diagram":
        content = html.escape(visual.get("content", ""))
        return f"<div class='visual-diagram'>Diagram: {content}</div>"
    content = html.escape(visual.get("content", ""))
    return f"<div class='visual-text'>{content}</div>"


def _render_scene(scene, index, total):
    p = []
    p.append(f"<section class='slide' id='{scene.scene_id}' data-index='{index}'>")
    p.append(f"  <div class='slide-progress'>{index + 1} / {total}</div>")
    p.append(f"  <h2>{html.escape(scene.title)}</h2>")
    p.append(f"  <p class='slide-objective'>{html.escape(scene.objective)}</p>")
    if getattr(scene, 'hook', None) and scene.hook:
        p.append(f"  <div class='slide-hook'>")
        p.append(f"    <span class='hook-label'>Why keep watching?</span>")
        p.append(f"    <span class='hook-text'>{html.escape(scene.hook)}</span>")
        p.append(f"  </div>")
    if getattr(scene, 'payoff', None) and scene.payoff:
        p.append(f"  <div class='slide-payoff'>")
        p.append(f"    <span class='payoff-label'>Key takeaway</span>")
        p.append(f"    <span class='payoff-text'>{html.escape(scene.payoff)}</span>")
        p.append(f"  </div>")
    p.append(f"  <div class='slide-content'>")
    p.append(f"    <div class='naration'>{html.escape(scene.narration)}</div>")
    p.append(f"    <div class='visual'>")
    p.append(f"      {_render_visual(scene.visual_plan.primary_visual)}")
    if scene.visual_plan.secondary_visual:
        p.append(f"      {_render_visual(scene.visual_plan.secondary_visual)}")
    p.append("    </div>")
    if scene.evidence_refs:
        p.append(f"    <div class='evidence'>")
        p.append(f"      <h4>References</h4>")
        for ref in scene.evidence_refs:
            p.append(f"      {_render_evidence(ref)}")
        p.append("    </div>")
    p.append("  </div>")
    p.append("</section>")
    return chr(10).join(p)


def render_html(ir, output_dir=None, filename=None):
    if output_dir is None:
        output_dir = OUTPUT_DIR
    if filename is None:
        filename = "presentation.html"

    out_path = Path(output_dir) / filename
    os.makedirs(Path(output_dir), exist_ok=True)

    slides_html = []
    for i, scene in enumerate(ir.scenes):
        slides_html.append(_render_scene(scene, i, len(ir.scenes)))

    lang = ir.metadata.language
    title = html.escape(ir.metadata.title)
    total = len(ir.scenes)
    style = resolve_style(ir.style)

    cs = style.color_scheme
    css_vars = f"""/* theme: {style.theme} */
:root {{
  --bg: {cs.bg};
  --surface: {cs.surface};
  --text: {cs.text};
  --text-secondary: {cs.text_secondary};
  --accent: {style.primary_color};
  --accent-dim: {cs.accent_dim};
  --code-bg: {cs.code_bg};
  --code-text: {cs.code_text};
  --border: {cs.border};
  --shadow: {cs.shadow};
  --font-family: {style.font_family};
  --radius: {style.border_radius};
}}
"""
    anim_map = {"fade": "slide-in", "slide-left": "slide-in-left",
                "slide-right": "slide-in-right", "slide-up": "slide-in-up", "none": "none"}
    anim_name = anim_map.get(style.transition, "slide-in")
    transition_css = f".slide.active{{animation:{anim_name} .35s ease}}"

    page = f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>{title}</title>
<style>
{css_vars}
{transition_css}
{CSS}
</style>
</head>
<body>
{chr(10).join(slides_html)}
<div class="controls">
  <button id="prevBtn" onclick="prevSlide()" disabled>Prev</button>
  <span class="slide-indicator">
    <span id="slideNum">1</span> / {total}
  </span>
  <button id="nextBtn" onclick="nextSlide()">Next</button>
</div>
<script>{JS}</script>
</body>
</html>"""

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page)

    return str(out_path)
