"""Chapter Generator - scene_plan.json -> per-chapter HTML pages.

Module 4 of 6: scene_plan.json -> chapters/ch_XX/index.html
"""

import json
from pathlib import Path
from src.models.scene import ScenePlan
from src.models.chapter import ChapterManifest, ChapterFiles, ChapterValidation
from src.utils.file_io import read_json, write_text, write_json


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=1920,height=1080">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.11.1/styles/github-dark.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.11.1/highlight.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/animejs/3.2.2/anime.min.js"></script>
<title>{title}</title>
<style>
:root {{
  --bg: {bg};
  --surface: {surface};
  --text: {text};
  --text-secondary: {text_secondary};
  --accent: {accent};
  --accent-dim: {accent_dim};
  --code-bg: {code_bg};
  --code-text: {code_text};
  --border: {border};
  --shadow: {shadow};
  --font: {font_family};
  --radius: {radius};
}}
.code-block {{ margin: 30px auto; max-width: 1200px; text-align: left; }}
.code-block pre {{ padding: 24px 32px; border-radius: var(--radius); background: var(--code-bg); color: var(--code-text); font-family: var(--font-mono, monospace); font-size: 22px; line-height: 1.6; overflow-x: auto; }}
.code-block code {{ font-family: var(--font-mono, monospace); }}
.compare-row {{ display: flex; align-items: center; justify-content: center; gap: 30px; margin: 40px 0; }}
.compare-old {{ background: var(--surface); color: var(--text-secondary); padding: 20px 40px; border-radius: var(--radius); font-size: 24px; border: 1px solid var(--border); }}
.compare-new {{ background: var(--accent-dim); color: var(--bg); padding: 20px 40px; border-radius: var(--radius); font-size: 24px; font-weight: 700; }}
.compare-arrow {{ font-size: 32px; color: var(--accent); }}
.label {{ display: block; font-size: 14px; opacity: 0.7; margin-bottom: 8px; text-transform: uppercase; }}
.flow-steps {{ display: flex; gap: 20px; justify-content: center; margin: 40px 0; }}
.flow-node {{ padding: 16px 28px; border-radius: var(--radius); font-size: 22px; border: 2px solid var(--border); }}
.flow-node.done {{ background: var(--surface); color: var(--text-secondary); border-color: var(--border); }}
.flow-node.current {{ background: var(--accent-dim); color: var(--bg); border-color: var(--accent); font-weight: 700; }}
.flow-node.pending {{ background: transparent; color: var(--text-mute, var(--text-secondary)); border-style: dashed; }}
.hero-num {{ font-size: 96px; font-weight: 900; color: var(--accent); letter-spacing: -2px; line-height: 1.1; }}
.dim {{ opacity: 0.4; }}
.highlight {{ background: var(--accent-dim); color: var(--bg); padding: 2px 8px; border-radius: 3px; }}
.asset-placeholder {{ border: 2px dashed var(--border); border-radius: var(--radius); padding: 40px; margin: 30px auto; max-width: 800px; color: var(--text-secondary); font-size: 20px; text-align: center; }}
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{
  width: 1920px; height: 1080px; overflow: hidden;
  background: var(--bg); color: var(--text);
  font-family: var(--font); display: flex; flex-direction: column;
}}
header {{
  padding: 20px 40px;
  border-bottom: 1px solid var(--border);
  background: var(--surface);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  display: flex; justify-content: space-between; align-items: center;
}}
header h1 {{ font-size: 24px; color: var(--accent); font-weight: 600; letter-spacing: -0.3px; }}
.chapter-badge {{ font-size: 14px; color: var(--text-secondary); background: var(--bg); padding: 6px 14px; border-radius: var(--radius); border: 1px solid var(--border); }}
main {{
  flex: 1; display: flex; align-items: center; justify-content: center;
  padding: 60px 80px;
}}
.step-content {{ max-width: 1400px; width: 100%; text-align: center; animation: fadeIn 0.5s cubic-bezier(0.16, 1, 0.3, 1); }}
@keyframes fadeIn {{ from {{ opacity: 0; transform: translateY(10px); }} to {{ opacity: 1; transform: translateY(0); }} }}
.step-title {{
  font-size: 48px; margin-bottom: 20px; color: var(--accent);
  font-weight: 700; letter-spacing: -0.5px;
}}
.step-body {{ font-size: 28px; line-height: 1.7; color: var(--text); max-width: 1200px; margin: 0 auto; }}
footer {{
  padding: 14px 40px;
  border-top: 1px solid var(--border);
  background: var(--surface);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  display: flex; justify-content: space-between; align-items: center;
  color: var(--text-secondary); font-size: 15px;
}}
.nav-btn {{
  background: var(--surface); color: var(--accent);
  border: 1px solid var(--border); padding: 10px 22px;
  border-radius: var(--radius); cursor: pointer; font-size: 16px;
  font-weight: 500; transition: all 0.2s;
  min-width: 90px; text-align: center;
}}
.nav-btn:hover {{ background: var(--accent); color: var(--bg); border-color: var(--accent); transform: scale(1.02); }}
.nav-btn:disabled {{ opacity: 0.3; cursor: default; }}
.nav-btn:disabled:hover {{ background: var(--surface); color: var(--accent); border-color: var(--border); }}
.step-indicator {{ display: flex; gap: 6px; align-items: center; }}
.step-dot {{
  width: 8px; height: 8px; border-radius: 50%;
  background: var(--border); transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
}}
.step-dot.active {{ background: var(--accent); width: 12px; height: 12px; box-shadow: 0 0 12px var(--accent-dim), 0 0 24px var(--accent-dim); }}
#narrationText {{ flex: 1; text-align: center; font-size: 20px; color: var(--text); padding: 0 20px; }}
.step-counter {{ font-size: 13px; color: var(--text-secondary); }}
</style>
</head>
<body>
<header>
  <h1>{title}</h1>
  <span class="chapter-badge">Chapter {chapter_num}</span>
</header>
<main id="mainContent"></main>
<footer>
  <button class="nav-btn" id="prevBtn" onclick="prevStep()" disabled>Prev</button>
  <div class="step-indicator" id="stepDots">{step_dots}</div>
  <span id="narrationText"></span>
  <span class="step-counter" id="stepCounter"></span>
  <button class="nav-btn" id="nextBtn" onclick="nextStep()">Next</button>
</footer>
<script>
var steps = {steps_json};
var narrations = {narrations_json};
var current = 0;
var total = steps.length;
function renderStep(i) {{
  if(i < 0 || i >= steps.length) return;
  current = i;
  document.getElementById("mainContent").innerHTML = steps[i].html;
  document.getElementById("narrationText").textContent = narrations[i] || "";
  document.getElementById("stepCounter").textContent = (i+1) + " / " + total;
  var dots = document.querySelectorAll(".step-dot");
  for(var j = 0; j < dots.length; j++) dots[j].classList.toggle("active", j === i);
  document.getElementById("prevBtn").disabled = (i === 0);
  document.getElementById("nextBtn").disabled = (i === steps.length - 1);
}}
function nextStep() {{ renderStep(current + 1); }}
function prevStep() {{ renderStep(current - 1); }}
document.addEventListener("keydown", function(e) {{
  if(e.key === "ArrowRight" || e.key === " ") {{ e.preventDefault(); nextStep(); }}
  if(e.key === "ArrowLeft") {{ e.preventDefault(); prevStep(); }}
}});
renderStep(0);
</script>
</body>
</html>"""


THEMES = {
    "dark-tech": {
        "bg": "#0d1117", "surface": "#161b22", "text": "#e6edf3",
        "text_secondary": "#8b949e", "accent": "#00D4AA", "accent_dim": "#008066",
        "code_bg": "#0d1117", "code_text": "#e6edf3",
        "border": "#30363d", "shadow": "rgba(0,0,0,0.4)",
        "font_family": "system-ui, sans-serif", "radius": "8px",
    },
    "light-minimal": {
        "bg": "#ffffff", "surface": "#f6f8fa", "text": "#1f2328",
        "text_secondary": "#656d76", "accent": "#2563eb", "accent_dim": "#1d4ed8",
        "code_bg": "#f6f8fa", "code_text": "#1f2328",
        "border": "#d0d7de", "shadow": "rgba(0,0,0,0.08)",
        "font_family": "system-ui, sans-serif", "radius": "8px",
    },
    "academic": {
        "bg": "#faf5ff", "surface": "#ffffff", "text": "#2d1b69",
        "text_secondary": "#6d5a9c", "accent": "#8b5cf6", "accent_dim": "#7c3aed",
        "code_bg": "#1e1b4b", "code_text": "#e0e7ff",
        "border": "#e9d5ff", "shadow": "rgba(139,92,246,0.12)",
        "font_family": "serif", "radius": "4px",
    },
    "corporate": {
        "bg": "#f0fdfa", "surface": "#ffffff", "text": "#134e4a",
        "text_secondary": "#5f8b89", "accent": "#0891b2", "accent_dim": "#0e7490",
        "code_bg": "#0c4a6e", "code_text": "#cffafe",
        "border": "#ccfbf1", "shadow": "rgba(8,145,178,0.1)",
        "font_family": "system-ui, sans-serif", "radius": "6px",
    },
    "gentleman": {
        "bg": "#FAF8F5", "surface": "#FFFFFF", "text": "#2C2416",
        "text_secondary": "#8B7E6A", "accent": "#B08D57", "accent_dim": "rgba(176,141,87,0.15)",
        "code_bg": "#2C2416", "code_text": "#FAF8F5",
        "border": "#E5E0D5", "shadow": "rgba(44,36,22,0.06)",
        "font_family": "'Inter', system-ui, -apple-system, sans-serif", "radius": "12px",
    },
    "apple-minimal": {
        "bg": "#F5F5F7", "surface": "#FFFFFF", "text": "#1D1D1F",
        "text_secondary": "#6E6E73", "accent": "#007AFF", "accent_dim": "rgba(0,122,255,0.12)",
        "code_bg": "#1D1D1F", "code_text": "#F5F5F7",
        "border": "#D2D2D7", "shadow": "rgba(0,0,0,0.04)",
        "font_family": "'Inter', system-ui, -apple-system, sans-serif", "radius": "12px",
    },
}


def generate_chapters(scene_plan_path, workspace_dir, theme="dark-tech"):
    """Generate independent HTML pages for each chapter."""
    scene = ScenePlan(**read_json(scene_plan_path))
    t = THEMES.get(theme, THEMES["dark-tech"])

    nar_map = {}
    chapter_title_map = {}
    try:
        script_data = read_json(str(Path(workspace_dir) / "planning" / "script.json"))
        from src.models.script import Script
        script_obj = Script(**script_data)
        for sec in script_obj.sections:
            for n in sec.narration:
                nar_map[n.id] = n.text
    except Exception:
        pass
    try:
        outline_data = read_json(str(Path(workspace_dir) / "planning" / "outline.json"))
        from src.models.outline import Outline
        outline_obj = Outline(**outline_data)
        for ch in outline_obj.chapters:
            chapter_title_map[ch.chapter_id] = ch.title
    except Exception:
        pass

    # Load enriched scenes if available
    enriched_map = {}
    enriched_path = Path(workspace_dir) / "scenes" / "enriched_scenes.json"
    if enriched_path.exists():
        try:
            enriched_data = read_json(str(enriched_path))
            for item in enriched_data.get("steps", []):
                enriched_map[item["step_id"]] = item.get("html", "")
        except Exception:
            pass

    ws = Path(workspace_dir) / "chapters"
    ws.mkdir(parents=True, exist_ok=True)

    # Load asset manifest for human-prepared materials
    asset_map = {}
    am_path = Path(workspace_dir) / "assets_manifest.json"
    if am_path.exists():
        try:
            am_data = read_json(str(am_path))
            from src.models.asset import AssetManifest
            am = AssetManifest(**am_data)
            for item in am.items:
                # Check if file actually exists
                fp = Path(workspace_dir) / item.target_path
                item.ready = fp.exists()
                asset_map[item.step_ref] = item
        except Exception:
            pass

    manifests = []
    total_steps = 0
    for ci, ch in enumerate(scene.chapters):
        cd = ws / ch.chapter_id
        cd.mkdir(parents=True, exist_ok=True)

        steps_data = []
        narrations = []
        # Title card step (chapter intro)
        steps_data.append({
            "html": f'<div class="step-content"><div class="step-title" style="font-size:80px;margin-bottom:30px;">第{ci+1}章</div><div class="step-body" style="font-size:48px;color:var(--accent);">{chapter_title_map.get(ch.chapter_id, "")}</div></div>'.replace("</script>", "<\\/script>"),
            "step_id": f"{ch.chapter_id}_title",
        })
        narrations.append(chapter_title_map.get(ch.chapter_id, ""))

        for step in ch.steps:
            enriched_html = enriched_map.get(step.step_id, "")
            if enriched_html:
                html_fragment = enriched_html
            else:
                nar_text = nar_map.get(step.narration_ref, step.title)
                body_lines = [f"<p>{nar_text}</p>"]
                asset_info = asset_map.get(step.step_id)
                asset_html = ""
                if asset_info and asset_info.ready:
                    if asset_info.type == "screenshot":
                        asset_html = f'<img src="../{asset_info.target_path}" style="max-width:100%;max-height:500px;border-radius:8px;margin-top:20px;border:1px solid var(--border);" alt="{asset_info.description}">'
                    elif asset_info.type == "recording":
                        asset_html = f'<video src="../{asset_info.target_path}" controls style="max-width:100%;max-height:500px;border-radius:8px;margin-top:20px;" alt="{asset_info.description}"></video>'
                    elif asset_info.type == "code":
                        try:
                            fp = Path(workspace_dir) / asset_info.target_path
                            code_content = read_text(str(fp))[:3000]
                            asset_html = f'<div class="code-block"><pre>{code_content}</pre></div>'
                        except Exception:
                            asset_html = ""
                elif asset_info:
                    asset_html = f'<div style="border:2px dashed var(--border);border-radius:8px;padding:30px;margin-top:20px;color:var(--text-secondary);text-align:center;">[素材] {asset_info.description}<br><small>-> {asset_info.target_path}</small></div>'
                type_badge = f'<span style="display:inline-block;padding:4px 12px;border:1px solid var(--border);border-radius:4px;font-size:14px;color:var(--text-secondary);margin-bottom:16px;">{step.type}</span>'
                html_fragment = (
                    '<div class="step-content">'
                    f'<div class="step-title">{step.title}</div>'
                    f'{type_badge}'
                    f'<div class="step-body">{"".join(body_lines)}</div>'
                    f'{asset_html}'
                    '</div>'
                )
            steps_data.append({"html": html_fragment.replace("</script>", "<\\/script>"), "step_id": step.step_id})
            narrations.append(step.title)

        dots = "".join(
            f'<span class="step-dot{" active" if i == 0 else ""}"></span>'
            for i in range(len(steps_data))
        )

        title_text = f"第{ci+1}章：{chapter_title_map.get(ch.chapter_id, ch.theme)}"
        html_content = HTML_TEMPLATE.format(
            title=title_text,
            chapter_num=ci + 1,
            step_dots=dots,
            steps_json=json.dumps(steps_data, ensure_ascii=False),
            narrations_json=json.dumps(narrations, ensure_ascii=False),
            **t,
        )

        index_path = str(cd / "index.html")
        # Inject autoplay support after format
        if '</script>' in html_content:
            html_content = html_content.replace(
                'renderStep(0);',
                'renderStep(0);var _ap=window.location.search.indexOf("autoplay=1")>=0;if(_ap){var _s=0;setInterval(function(){_s++;if(_s>=steps.length)_s=0;renderStep(_s);},1e4);}'
            )
        write_text(index_path, html_content)

        m = ChapterManifest(
            chapter_id=ch.chapter_id,
            files=ChapterFiles(html=index_path, css="", js=""),
            status="generated",
            validation=ChapterValidation(passed=True, issues=[]),
        )
        write_json(str(cd / "chapter_manifest.json"), m.model_dump())
        manifests.append(m)
        total_steps += len(ch.steps)
        print(f"  {ch.chapter_id}: {len(ch.steps)} steps -> {index_path}")

    print(f"  Total: {len(manifests)} chapters, {total_steps} steps")
    return str(ws), manifests
