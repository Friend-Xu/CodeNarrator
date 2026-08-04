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
<link rel="stylesheet" href="{hljs_css}">
<script src="{hljs_js}"></script>
<script src="{echarts_js}"></script>

<script src="{gsap_js}"></script>
<title>{title}</title>
<style>
:root {{
  --bg: {bg};
  --bg2: {bg2};
  --surface: {surface};
  --text: {text};
  --text-secondary: {text_secondary};
  --accent: {accent};
  --accent-dim: {accent_dim};
  --code-bg: {code_bg};
  --code-text: {code_text};
  --border: {border};
  --shadow: {shadow};
  --glow: {glow};
  --font: {font_family};
  --font-mono: 'Cascadia Code', 'JetBrains Mono', 'Fira Code', monospace;
  --radius: {radius};
}}
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{
  width: 1920px; height: 1080px; overflow: hidden;
  background: linear-gradient(135deg, var(--bg) 0%, var(--bg2) 50%, var(--bg) 100%);
  color: var(--text); font-family: var(--font);
  display: flex; flex-direction: column; position: relative;
}}
body::before {{
  content: ""; position: absolute; inset: 0;
  background: radial-gradient(ellipse 80% 50% at 50% 40%, var(--accent-dim) 0%, transparent 70%);
  pointer-events: none; z-index: 0;
}}
header {{
  padding: 24px 56px; position: relative; z-index: 1;
  border-bottom: 1px solid var(--border);
  background: linear-gradient(180deg, var(--surface), transparent);
  backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px);
  display: flex; justify-content: space-between; align-items: center;
}}
header h1 {{ font-size: 26px; color: var(--accent); font-weight: 600; letter-spacing: -0.3px; }}
.chapter-badge {{ font-size: 15px; color: var(--text-secondary); background: var(--bg); padding: 8px 18px; border-radius: var(--radius); border: 1px solid var(--border); letter-spacing: 0.5px; }}
main {{
  flex: 1; display: flex; align-items: center; justify-content: center;
  padding: 90px 140px; position: relative; z-index: 1;
}}
.step-content {{ max-width: 1400px; width: 100%; text-align: center; }}
[data-gsap] {{ opacity: 0; }}
.step-title {{
  font-size: 56px; margin-bottom: 28px; color: var(--accent);
  font-weight: 700; letter-spacing: -0.5px; line-height: 1.25;
}}
.step-body {{
  font-size: 30px; line-height: 1.75; color: var(--text);
  max-width: 900px; margin: 0 auto;
  border-left: 3px solid var(--accent-dim); padding-left: 28px; text-align: left;
}}
.title-card-title {{
  font-size: 80px !important; margin-bottom: 32px !important;
  color: var(--accent) !important; font-weight: 800 !important;
  letter-spacing: -1px !important; position: relative;
}}
.title-card-subtitle {{
  font-size: 48px; color: var(--accent); font-weight: 300;
  opacity: 0.85; position: relative;
}}
/* Chapter number watermark behind title card */
.title-watermark::after {{
  content: attr(data-chapter-num);
  position: absolute; top: 50%; left: 50%; transform: translate(-50%,-50%);
  font-size: 420px; font-weight: 900; color: var(--accent);
  opacity: 0.025; pointer-events: none; white-space: nowrap;
  letter-spacing: -20px;
}}
.code-block {{
  margin: 36px auto; max-width: 1300px; text-align: left; position: relative;
}}
.code-block pre {{
  padding: 32px 40px; border-radius: var(--radius); position: relative;
  background: var(--code-bg); color: var(--code-text);
  font-family: var(--font-mono); font-size: 24px; line-height: 1.7; overflow-x: auto;
  border: 1px solid var(--border); box-shadow: 0 4px 24px var(--shadow);
}}
/* macOS window dots on code blocks */
.code-block pre::before {{
  content: ""; display: block; margin-bottom: 20px; height: 12px;
  background: radial-gradient(circle 6px at 6px 50%, #ff5f56 0%, #ff5f56 40%, transparent 40%),
              radial-gradient(circle 6px at 26px 50%, #ffbd2e 0%, #ffbd2e 40%, transparent 40%),
              radial-gradient(circle 6px at 46px 50%, #27c93f 0%, #27c93f 40%, transparent 40%);
  opacity: 0.6;
}}
.code-block code {{ font-family: var(--font-mono); }}
.code-lang {{ position: absolute; top: 10px; right: 16px; font-size: 11px; color: var(--text-secondary); opacity: 0.5; font-family: var(--font-mono); text-transform: uppercase; }}
.compare-row {{ display: flex; align-items: center; justify-content: center; gap: 30px; margin: 50px 0; }}
.compare-card {{ padding: 28px 36px; border-radius: var(--radius); text-align: center; flex: 1; }}
.compare-card.before {{ background: rgba(239,68,68,0.04); border: 1px solid rgba(239,68,68,0.15); }}
.compare-card.after {{ background: rgba(39,174,96,0.04); border: 1px solid rgba(39,174,96,0.15); }}
.compare-card .c-icon {{ font-size: 48px; margin-bottom: 8px; }}
.compare-card .c-title {{ font-weight: 700; font-size: 22px; margin-bottom: 8px; }}
.compare-card .c-list {{ font-size: 16px; color: var(--text-secondary); line-height: 2.2; }}
.compare-arrow {{ font-size: 36px; color: var(--accent); font-weight: 700; }}
.stat-badge {{ display: inline-flex; flex-direction: column; align-items: center; padding: 20px 32px; border-radius: var(--radius); min-width: 140px; }}
.stat-badge.good {{ background: rgba(39,174,96,0.1); color: #27ae60; }}
.stat-badge.bad {{ background: rgba(239,68,68,0.08); color: #ef4444; }}
.stat-badge .val {{ font-size: 120px; font-weight: 900; line-height: 1; }}
.stat-badge .lbl {{ font-size: 18px; margin-top: 8px; opacity: 0.7; }}
/* ═══ Warning Card ═══ */
.warning {{ display: flex; align-items: flex-start; gap: 14px; padding: 20px 28px; border-radius: var(--radius); font-size: 15px; line-height: 1.6; max-width: 700px; }}
.warning .w-icon {{ font-size: 28px; flex-shrink: 0; margin-top: 2px; }}
.warning .w-title {{ font-weight: 700; font-size: 17px; color: var(--text); margin-bottom: 4px; }}
.warning .w-body {{ font-size: 14px; color: var(--text-secondary); }}
.warning.danger {{ background: rgba(239,68,68,0.06); border: 1px solid rgba(239,68,68,0.2); }}
.warning.warn {{ background: rgba(245,158,11,0.06); border: 1px solid rgba(245,158,11,0.2); }}
.warning.info {{ background: rgba(59,130,246,0.06); border: 1px solid rgba(59,130,246,0.2); }}
/* ═══ Diff View ═══ */
.diff-block {{ background: var(--surface); border: 1px solid var(--border); border-radius: 8px; overflow: hidden; max-width: 900px; }}
.diff-head {{ padding: 8px 20px; font-size: 12px; color: var(--text-secondary); border-bottom: 1px solid var(--border); font-family: var(--font-mono); }}
.diff-line {{ font-family: var(--font-mono); font-size: 20px; padding: 4px 20px; line-height: 1.6; }}
.diff-line.add {{ background: rgba(39,174,96,0.08); color: #27ae60; }} .diff-line.add::before {{ content: "+ "; font-weight: 700; }}
.diff-line.del {{ background: rgba(239,68,68,0.06); color: #ef4444; }} .diff-line.del::before {{ content: "- "; font-weight: 700; }}
.diff-line.ctx {{ color: var(--text-secondary); }} .diff-line.ctx::before {{ content: "  "; }}
/* ═══ Timeline ═══ */
.timeline-h {{ display: flex; align-items: flex-start; gap: 0; padding: 20px 0; }}
.timeline-h .t-step {{ flex: 1; text-align: center; position: relative; padding-top: 28px; }}
.timeline-h .t-step::before {{ content: ""; position: absolute; top: 8px; left: 0; right: 0; height: 2px; background: var(--border); }}
.timeline-h .t-step:first-child::before {{ left: 50%; }}
.timeline-h .t-step:last-child::before {{ right: 50%; }}
.timeline-h .t-dot {{ width: 18px; height: 18px; border-radius: 50%; background: var(--surface); border: 2px solid var(--border); margin: 0 auto; position: relative; z-index: 1; }}
.timeline-h .t-dot.done {{ background: #27ae60; border-color: #27ae60; }}
.timeline-h .t-dot.current {{ background: var(--accent); border-color: var(--accent); box-shadow: 0 0 14px var(--accent-dim); }}
.timeline-h .t-label {{ font-size: 14px; color: var(--text-secondary); margin-top: 10px; }}
.timeline-h .t-label strong {{ display: block; font-size: 16px; color: var(--text); margin-bottom: 2px; }}
/* ═══ Terminal ═══ */
.terminal {{ background: #1e1e1e; border-radius: 10px; padding: 28px 36px; font-family: var(--font-mono); color: #d4d4d4; font-size: 20px; line-height: 2; max-width: 800px; position: relative; }}
.terminal::before {{ content: ""; display: block; margin-bottom: 16px; height: 10px; background: radial-gradient(circle 5px at 5px 50%, #ff5f56 0%, #ff5f56 40%, transparent 40%), radial-gradient(circle 5px at 20px 50%, #ffbd2e 0%, #ffbd2e 40%, transparent 40%), radial-gradient(circle 5px at 35px 50%, #27c93f 0%, #27c93f 40%, transparent 40%); opacity: 0.7; }}
.terminal .t-prompt {{ color: #6a9955; }}
.terminal .t-output {{ color: #ce9178; }}
.terminal .t-dim {{ color: #608b4e; }}
/* ═══ Key Combo ═══ */
.key {{ display: inline-block; padding: 5px 12px; font-family: var(--font-mono); font-size: 14px; background: var(--surface); border: 1px solid var(--border); border-radius: 6px; color: var(--text); box-shadow: 0 1px 0 var(--border); margin: 0 2px; }}
.key-combo {{ display: inline-flex; align-items: center; gap: 4px; font-size: 14px; color: var(--text-secondary); margin: 8px 0; }}
.key-combo .plus {{ opacity: 0.4; }}
/* ═══ Takeaway ═══ */
.takeaway {{ background: var(--accent-dim); border-left: 3px solid var(--accent); padding: 16px 28px; border-radius: 0 var(--radius) var(--radius) 0; font-size: 16px; color: var(--text); line-height: 1.6; max-width: 800px; }}
.takeaway strong {{ color: var(--accent); }}
.label {{ display: block; font-size: 13px; opacity: 0.6; margin-bottom: 10px; text-transform: uppercase; letter-spacing: 2px; }}
.flow-steps {{ display: flex; gap: 20px; justify-content: center; margin: 50px 0; align-items: center; }}
.flow-node {{
  padding: 20px 36px; border-radius: var(--radius); font-size: 24px;
  border: 2px solid var(--border); position: relative;
  transition: all 0.3s ease;
}}
/* Connector lines between flow nodes */
.flow-node:not(:last-child)::after {{
  content: ""; position: absolute; left: 100%; top: 50%;
  width: 20px; height: 0; border-top: 2px solid var(--border);
  transform: translateY(-1px);
}}
.flow-node.done {{
  background: var(--surface); color: var(--text-secondary); border-color: var(--border);
}}
.flow-node.current {{
  background: var(--accent-dim); color: var(--bg); border-color: var(--accent);
  font-weight: 700; box-shadow: 0 0 28px var(--accent-dim);
}}
.flow-node.pending {{
  background: transparent; color: var(--text-mute, var(--text-secondary));
  border-style: dashed; border-color: var(--border);
}}
.hero-num {{
  font-size: 120px; font-weight: 900; color: var(--accent);
  letter-spacing: -3px; line-height: 1.1;
  display: inline-block; position: relative;
}}
/* Decorative ring around stat number */
.hero-num::after {{
  content: ""; position: absolute; top: 50%; left: 50%;
  transform: translate(-50%,-50%);
  width: 220px; height: 220px; border-radius: 50%;
  border: 3px solid var(--accent-dim); opacity: 0.3;
}}
.dim {{ opacity: 0.35; }}
.highlight {{
  background: var(--accent-dim); color: var(--bg);
  padding: 3px 12px; border-radius: 4px; font-weight: 600;
}}
.asset-placeholder {{
  border: 2px dashed var(--border); border-radius: var(--radius);
  padding: 50px; margin: 40px auto; max-width: 900px;
  color: var(--text-secondary); font-size: 22px; text-align: center;
}}
.goal-item {{
  padding: 18px 36px; margin: 12px 0; font-size: 26px; text-align: left;
  border-left: 3px solid var(--accent-dim);
  background: linear-gradient(90deg, var(--surface), transparent);
  border-radius: 0 var(--radius) var(--radius) 0; max-width: 1000px; margin-left: auto; margin-right: auto;
}}
footer {{
  padding: 16px 56px; position: relative; z-index: 1;
  border-top: 1px solid var(--border);
  background: linear-gradient(0deg, var(--surface), transparent);
  backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px);
  display: flex; justify-content: space-between; align-items: center;
  color: var(--text-secondary); font-size: 15px;
}}
.nav-btn {{
  background: var(--surface); color: var(--accent);
  border: 1px solid var(--border); padding: 12px 28px;
  border-radius: var(--radius); cursor: pointer; font-size: 17px;
  font-weight: 500; transition: all 0.2s;
  min-width: 100px; text-align: center;
}}
.nav-btn:hover {{ background: var(--accent); color: var(--bg); border-color: var(--accent); transform: scale(1.03); }}
.nav-btn:disabled {{ opacity: 0.25; cursor: default; pointer-events: none; }}
.nav-btn:disabled:hover {{ background: var(--surface); color: var(--accent); border-color: var(--border); transform: none; }}
.step-indicator {{ display: flex; gap: 8px; align-items: center; }}
.step-dot {{
  width: 8px; height: 8px; border-radius: 50%;
  background: var(--border); transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
}}
.step-dot.active {{
  background: var(--accent); width: 12px; height: 12px;
  box-shadow: 0 0 16px var(--accent-dim), 0 0 32px var(--accent-dim);
}}
#narrationText {{ flex: 1; text-align: center; font-size: 21px; color: var(--text); padding: 0 24px; opacity: 0.85; }}
.step-counter {{ font-size: 14px; color: var(--text-secondary); }}
/* ═══ Glass Panel ═══ */
.glass-panel {{ background: rgba(255,255,255,0.45); backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px); border: 1px solid rgba(255,255,255,0.5); border-radius: var(--radius); padding: 28px; box-shadow: 0 4px 20px rgba(0,0,0,0.04); position: relative; z-index: 1; }}
/* ═══ Narration Bar ═══ */
.narration-bar {{ padding: 14px 60px; font-size: 15px; color: var(--text-secondary); text-align: center; border-top: 1px solid var(--border); background: linear-gradient(0deg, rgba(255,255,255,0.85), transparent); }}
/* ═══ Density: Adaptive Typography ═══ */
.normal .step-title {{ font-size: 36px; }}
.normal .step-body {{ font-size: 18px; }}
.normal .code-block code, .normal .code-block pre {{ font-size: 18px; }}
.normal .terminal {{ font-size: 16px; }}
.normal .flow-node {{ font-size: 18px; padding: 14px 28px; }}
.normal .compare-card .c-list {{ font-size: 14px; }}
.normal .diff-line {{ font-size: 16px; }}
.normal .timeline-h .t-label strong {{ font-size: 14px; }}
.sparse .step-title {{ font-size: 52px; font-weight: 800; }}
.sparse .step-body {{ font-size: 24px; }}
.sparse .code-block code, .sparse .code-block pre {{ font-size: 24px; }}
.sparse .terminal {{ font-size: 20px; }}
.sparse .flow-node {{ font-size: 24px; padding: 18px 36px; }}
.sparse .compare-card .c-list {{ font-size: 16px; }}
.sparse .diff-line {{ font-size: 18px; }}
.sparse .timeline-h .t-label strong {{ font-size: 16px; }}
.hero .step-title {{ font-size: 72px; font-weight: 900; }}
.hero .step-body {{ font-size: 32px; }}
.hero .code-block code, .hero .code-block pre {{ font-size: 32px; }}
.hero .terminal {{ font-size: 24px; }}
.hero .flow-node {{ font-size: 32px; padding: 24px 48px; }}
.hero .compare-card .c-list {{ font-size: 20px; }}
.hero .diff-line {{ font-size: 24px; }}
.hero .timeline-h .t-label strong {{ font-size: 20px; }}
/* ═══ ECharts Chart Container ═══ */
.echarts-chart {{ width: 100%; max-width: 1200px; margin: 0 auto; }}
.echarts-chart .chart-inner {{ width: 100%; }}
.normal .echarts-chart .chart-inner {{ height: 420px; }}
.sparse .echarts-chart .chart-inner {{ height: 550px; }}
.hero .echarts-chart .chart-inner {{ height: 600px; }}
.chart-row {{ display: flex; gap: 20px; flex-wrap: wrap; justify-content: center; }}
.chart-row .echarts-chart {{ flex: 1; min-width: 300px; }}
{extra_css}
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
  var main = document.getElementById("mainContent");
  main.innerHTML = steps[i].html;
  // Auto-density: detect content length and scale typography
  var textLen = (main.textContent || "").replace(/\\s/g, "").length;
  main.classList.remove("normal", "sparse", "hero");
  if (textLen < 80) main.classList.add("hero");
  else if (textLen < 400) main.classList.add("sparse");
  else main.classList.add("normal");
  // ECharts init: find [data-echarts] elements and render charts
  var chartEls = main.querySelectorAll('[data-echarts]');
  for(var ci = 0; ci < chartEls.length; ci++) {{
    var el = chartEls[ci];
    var container = el.querySelector('.chart-inner');
    if(!container) continue;
    try {{
      var opt = JSON.parse(el.getAttribute('data-echarts'));
      var chart = echarts.init(container, null, {{ renderer: 'svg' }});
      chart.setOption(opt);
      el._echart = chart;
    }} catch(e) {{}}
  }}
  // GSAP entrance + data-gsap animation engine
  // data-gsap engine + container entrance
  window._gsapDone = false;
  var tl = gsap.timeline({{ onComplete: function() {{ window._gsapDone = true; }} }});
  tl.fromTo(main, {{ opacity: 0 }}, {{ opacity: 1, duration: 0.5, ease: "power2.out" }});

  var animEls = main.querySelectorAll('[data-gsap]');
  for(var ae = 0; ae < animEls.length; ae++) {{
    var el = animEls[ae];
    var anim = el.getAttribute('data-gsap');
    var delay = parseFloat(el.getAttribute('data-gsap-delay') || '0');
    var toVal = el.getAttribute('data-gsap-to') || '';
    if(anim === 'fade-up') {{
      tl.fromTo(el, {{ opacity: 0, y: 40 }}, {{ opacity: 1, y: 0, duration: 0.6, ease: "power2.out" }}, "-=0.3");
    }} else if(anim === 'slide-left') {{
      tl.fromTo(el, {{ opacity: 0, x: -60 }}, {{ opacity: 1, x: 0, duration: 0.55, ease: "power2.out" }}, "-=0.2");
    }} else if(anim === 'slide-right') {{
      tl.fromTo(el, {{ opacity: 0, x: 60 }}, {{ opacity: 1, x: 0, duration: 0.55, ease: "power2.out" }}, "-=0.2");
    }} else if(anim === 'pulse') {{
      tl.fromTo(el, {{ scale: 0.85, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.4, ease: "back.out(1.5)" }}, "-=0.1");
      tl.to(el, {{ boxShadow: "0 0 20px var(--accent-dim)" }}, "-=0.1");
    }} else if(anim === 'check-pop') {{
      tl.fromTo(el, {{ scale: 0, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.4, ease: "back.out(2)" }}, "-=0.1");
    }} else if(anim === 'counter' && toVal) {{
      tl.fromTo(el, {{ opacity: 0, scale: 0.5 }}, {{ opacity: 1, scale: 1, duration: 0.3, ease: "power2.out" }}, "-=0.3");
      tl.to(el, {{ innerText: toVal, duration: 1.2, ease: "power2.out", snap: {{ innerText: 1 }} }}, "-=0.2");
    }} else if(anim === 'glow') {{
      tl.fromTo(el, {{ opacity: 0 }}, {{ opacity: 1, duration: 0.3 }});
      tl.to(el, {{ boxShadow: "0 0 12px var(--accent)", duration: 0.4 }});
      tl.to(el, {{ boxShadow: "0 0 0px var(--accent)", duration: 0.6 }});
    }} else if(anim === 'stagger-fade') {{
      tl.fromTo(el, {{ opacity: 0, y: 30 }}, {{ opacity: 1, y: 0, duration: 0.45, ease: "power2.out" }}, "-=0.35+" + delay.toFixed(2));
    }} else if(anim === 'stagger-pop') {{
      tl.fromTo(el, {{ opacity: 0, scale: 0.5 }}, {{ opacity: 1, scale: 1, duration: 0.45, ease: "back.out(1.7)" }}, "-=0.35+" + delay.toFixed(2));
    }} else if(anim === 'node-appear') {{
      tl.fromTo(el, {{ opacity: 0, scale: 0.7 }}, {{ opacity: 1, scale: 1, duration: 0.4, ease: "power2.out" }}, "-=0.3+" + delay.toFixed(2));
    }} else if(anim === 'pulse-accent') {{
      tl.fromTo(el, {{ scale: 0.8 }}, {{ scale: 1.1, duration: 0.35, ease: "power2.out" }});
      tl.to(el, {{ scale: 1, duration: 0.25, ease: "power2.out" }});
    }} else if(anim === 'timeline-dot') {{
      tl.to(el, {{ backgroundColor: "#27ae60", borderColor: "#27ae60", duration: 0.35, ease: "power2.out" }}, "-=0.1+" + delay.toFixed(2));
    }} else if(anim === 'timeline-dot-current') {{
      tl.to(el, {{ backgroundColor: getComputedStyle(document.documentElement).getPropertyValue('--accent').trim(), borderColor: getComputedStyle(document.documentElement).getPropertyValue('--accent').trim(), boxShadow: "0 0 14px " + getComputedStyle(document.documentElement).getPropertyValue('--accent-dim').trim(), duration: 0.35, ease: "power2.out" }}, "-=0.1+" + delay.toFixed(2));
    }} else {{
      tl.fromTo(el, {{ opacity: 0, y: 30 }}, {{ opacity: 1, y: 0, duration: 0.5, ease: "power2.out" }}, "-=0.3");
    }}
  }}
  // Sync step-counter and dots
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
        "bg": "#0d1117", "bg2": "#0a0e13", "surface": "#161b22",
        "text": "#e6edf3", "text_secondary": "#8b949e",
        "accent": "#00D4AA", "accent_dim": "#008066",
        "code_bg": "#0d1117", "code_text": "#e6edf3",
        "border": "#30363d", "shadow": "rgba(0,0,0,0.4)",
        "glow": "rgba(0,212,170,0.06)",
        "font_family": "system-ui, sans-serif", "radius": "8px",
    },
    "light-minimal": {
        "bg": "#ffffff", "bg2": "#f0f2f5", "surface": "#f6f8fa",
        "text": "#1f2328", "text_secondary": "#656d76",
        "accent": "#2563eb", "accent_dim": "#1d4ed8",
        "code_bg": "#f6f8fa", "code_text": "#1f2328",
        "border": "#d0d7de", "shadow": "rgba(0,0,0,0.08)",
        "glow": "rgba(37,99,235,0.06)",
        "font_family": "system-ui, sans-serif", "radius": "8px",
    },
    "academic": {
        "bg": "#faf5ff", "bg2": "#f3e8ff", "surface": "#ffffff",
        "text": "#2d1b69", "text_secondary": "#6d5a9c",
        "accent": "#8b5cf6", "accent_dim": "#7c3aed",
        "code_bg": "#1e1b4b", "code_text": "#e0e7ff",
        "border": "#e9d5ff", "shadow": "rgba(139,92,246,0.12)",
        "glow": "rgba(139,92,246,0.06)",
        "font_family": "serif", "radius": "4px",
    },
    "corporate": {
        "bg": "#f0fdfa", "bg2": "#e6faf5", "surface": "#ffffff",
        "text": "#134e4a", "text_secondary": "#5f8b89",
        "accent": "#0891b2", "accent_dim": "#0e7490",
        "code_bg": "#0c4a6e", "code_text": "#cffafe",
        "border": "#ccfbf1", "shadow": "rgba(8,145,178,0.1)",
        "glow": "rgba(8,145,178,0.06)",
        "font_family": "system-ui, sans-serif", "radius": "6px",
    },
    "gentleman": {
        "bg": "#FAF8F5", "bg2": "#F0ECE5", "surface": "#FFFFFF",
        "text": "#2C2416", "text_secondary": "#8B7E6A",
        "accent": "#B08D57", "accent_dim": "rgba(176,141,87,0.15)",
        "code_bg": "#2C2416", "code_text": "#FAF8F5",
        "border": "#E5E0D5", "shadow": "rgba(44,36,22,0.06)",
        "glow": "rgba(176,141,87,0.06)",
        "font_family": "'Inter', system-ui, -apple-system, sans-serif", "radius": "12px",
    },
    "apple-minimal": {
        "bg": "#F5F5F7", "bg2": "#EBEBED", "surface": "#FFFFFF",
        "text": "#1D1D1F", "text_secondary": "#6E6E73",
        "accent": "#007AFF", "accent_dim": "rgba(0,122,255,0.12)",
        "code_bg": "#1D1D1F", "code_text": "#F5F5F7",
        "border": "#D2D2D7", "shadow": "rgba(0,0,0,0.04)",
        "glow": "rgba(0,122,255,0.05)",
        "font_family": "'Inter', system-ui, -apple-system, sans-serif", "radius": "12px",
    },
}

# M4-01（C-041）：preset typography → font-family 覆盖（system = 保持 theme 默认）
_FONT_BY_TYPOGRAPHY = {
    "mono": "'Cascadia Code','JetBrains Mono','Fira Code',monospace",
    "serif": "Georgia,'Noto Serif SC','Songti SC',serif",
    "system": None,
}

# M4-01（C-041）：preset illustration_style → 装饰 CSS 注入
# （diagram = 空注入，默认结构化基线——验收对比锚点）
_ILLUSTRATION_CSS = {
    "diagram": "",
    "abstract": (
        "body::before{background:"
        "radial-gradient(ellipse 55% 40% at 18% 28%,var(--accent-dim) 0%,transparent 60%),"
        "radial-gradient(ellipse 50% 38% at 82% 72%,var(--accent-dim) 0%,transparent 65%),"
        "radial-gradient(ellipse 40% 30% at 50% 50%,var(--glow) 0%,transparent 70%);"
        "filter:blur(3px);}"
        ".step-title{letter-spacing:0.4px;font-weight:600;}"
    ),
    "screenshot": (
        ".step-content{background:var(--surface);border:1px solid var(--border);"
        "border-radius:calc(var(--radius) + 4px);padding:48px 64px;"
        "box-shadow:0 8px 32px var(--shadow);}"
    ),
    "flow": (
        ".step-body{border-left-width:4px;}"
        ".flow-node{border-width:3px;}"
        ".flow-node:not(:last-child)::after{border-top-width:3px;}"
    ),
}


def generate_chapters(scene_plan_path, workspace_dir, theme="dark-tech",
                      render_manifest_path=None, output_dir=None):
    """Generate independent HTML pages for each chapter.

    render_manifest_path（M4-01，C-041）: 提供时 manifest 是渲染唯一
    输入——每章 theme/typography/illustration/render_defaults 均从
    manifest 消费（优先于 theme 参数）；无 manifest 时行为与旧版完全
    一致（向后兼容，M1/M2 链不变）。
    output_dir: 缺省 <workspace>/chapters（旧路径）；M4-01 渲染输出
    <workspace>/renders（用户裁决）。
    """
    scene = ScenePlan(**read_json(scene_plan_path))
    t = THEMES.get(theme, THEMES["dark-tech"])

    manifest_decls = {}
    if render_manifest_path:
        from src.modules.render_manifest import load_manifest
        manifest = load_manifest(render_manifest_path)
        manifest_decls = {ch.chapter_id: ch for ch in manifest.chapters}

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
        for ch in outline_data.get("chapters", []):
            chapter_title_map[ch["chapter_id"]] = ch.get("title", "")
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

    ws = Path(output_dir) if output_dir else Path(workspace_dir) / "chapters"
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

    # 前端资源：本地 vendor 优先，缺失回退 CDN
    from src.utils.vendor import resolve_sources
    vendor = resolve_sources(Path(workspace_dir))
    vendor_src = {
        "hljs_css": vendor["highlight.min.css"],
        "hljs_js": vendor["highlight.min.js"],
        "echarts_js": vendor["echarts.min.js"],
        "gsap_js": vendor["gsap.min.js"],
    }

    manifests = []
    total_steps = 0
    for ci, ch in enumerate(scene.chapters):
        cd = ws / ch.chapter_id
        cd.mkdir(parents=True, exist_ok=True)

        # M4-01：manifest 消费（渲染唯一输入）——每章 theme/typography/
        # illustration/render_defaults 从声明取，写 render_meta.json 消费证据
        extra_css = ""
        render_meta = None
        decl = manifest_decls.get(ch.chapter_id)
        if decl:
            t = dict(THEMES.get(decl.theme, THEMES["dark-tech"]))
            vd = decl.scene_refs[0].visual_direction if decl.scene_refs else None
            if vd:
                font = _FONT_BY_TYPOGRAPHY.get(vd.typography.value)
                if font:
                    t["font_family"] = font
                extra_css = _ILLUSTRATION_CSS.get(vd.illustration_style.value, "")
            render_meta = {
                "chapter_id": ch.chapter_id,
                "theme": decl.theme,
                "visual_direction": vd.model_dump() if vd else {},
                "render_defaults": decl.render_defaults.model_dump(),
            }

        steps_data = []
        narrations = []
        ch_title = chapter_title_map.get(ch.chapter_id, "")
        # Title card step (chapter intro) with watermark
        steps_data.append({
            "html": f'<div class="step-content title-watermark" data-chapter-num="{ci+1:02d}"><div class="step-title title-card-title">第{ci+1}章</div><div class="step-body title-card-subtitle">{ch_title}</div></div>'.replace("</script>", "<\\/script>"),
            "step_id": f"{ch.chapter_id}_title",
        })
        narrations.append(ch_title)

        for step in ch.steps:
            enriched_html = enriched_map.get(step.step_id, "")
            if enriched_html and len(enriched_html) > 50:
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
            extra_css=extra_css,
            **vendor_src,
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
        if render_meta:
            write_json(str(cd / "render_meta.json"), render_meta)
        manifests.append(m)
        total_steps += len(ch.steps)
        print(f"  {ch.chapter_id}: {len(ch.steps)} steps -> {index_path}")

    print(f"  Total: {len(manifests)} chapters, {total_steps} steps")
    return str(ws), manifests
