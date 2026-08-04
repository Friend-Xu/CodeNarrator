"""M4-01 MVP：创作资产 → 完整 HTML 讲解页（manifest 的可见产物）。

最小可行版：script + scene + audio → 单个自包含 HTML 页面。
不是完整 Render Pipeline（渲染清单/动画/编码后置）。
"""

from html import escape

from src.core.artifacts import ArtifactStore
from src.renderers.html.registry import HtmlRenderer

_CSS = """
  * { box-sizing: border-box; }
  body { margin: 0; background: #0f1220; color: #e6e9f5; font-family: 'Segoe UI', 'Microsoft YaHei', sans-serif; }
  .page { max-width: 860px; margin: 0 auto; padding: 48px 24px 64px; }
  header { border-bottom: 1px solid #262b45; padding-bottom: 24px; margin-bottom: 32px; }
  h1 { font-size: 28px; margin: 0 0 8px; color: #9da9ff; }
  .sub { color: #7c8496; font-size: 13px; }
  .chapter { margin-bottom: 36px; }
  h2 { font-size: 19px; color: #8d97ff; margin: 0 0 14px; }
  .step { background: #171a2a; border: 1px solid #262b45; border-radius: 12px;
          padding: 16px 18px; margin-bottom: 12px; }
  .badge { display: inline-block; background: #262b45; color: #aab3d1; border-radius: 6px;
           padding: 2px 8px; font-size: 11px; font-weight: 700; margin-right: 6px; }
  .badge.intent { background: #2b2f52; color: #9da9ff; }
  .narration { font-size: 14.5px; line-height: 1.8; color: #d4d9ee; margin: 10px 0; }
  audio { width: 100%; height: 34px; margin-top: 6px; }
  .scene-wrap { margin-top: 24px; }
  footer { margin-top: 40px; padding-top: 16px; border-top: 1px solid #262b45;
           color: #5d6478; font-size: 12px; }
"""


def render_presentation(store: ArtifactStore) -> str:
    """完整讲解页：标题 + 章节步骤（旁白/意图/时长/音频）+ 场景渲染。"""
    script = store.read("script")
    if not script:
        raise RuntimeError("script 不存在，先生成脚本")
    from src.services.materialize import material_view
    materials = material_view(store)
    mat_title = materials[0]["title"] if materials else ""
    mat_source = "、".join(m["source"] for m in materials) or "—"
    title = mat_title or script["content"]["title"]

    scene_html = ""
    scene = store.read("scene")
    if scene:
        try:
            r = HtmlRenderer().render(scene["content"], {})
            scene_html = f'<div class="scene-wrap">{r["content"]["html"]}</div>'
        except Exception:
            scene_html = ""  # 场景渲染失败不阻断整页（MVP 降级）

    chapters_html = []
    for ch in script["content"]["chapters"]:
        rows = []
        for st in ch["steps"]:
            aid = (st.get("audio") or {}).get("artifact_id")
            audio_html = ""
            if aid:
                doc = store.read(aid)
                v = doc["version"] if doc else 1
                audio_html = (f'<audio controls preload="none" '
                              f'src="/api/media/audio/{aid}_v{v}.mp3"></audio>')
            rows.append(
                f'<section class="step"><div><span class="badge">{escape(st["id"])}</span>'
                f'<span class="badge intent">{escape(st["purpose"]["intent"])}</span>'
                f'<span class="badge">{st["duration_sec"]}s</span></div>'
                f'<p class="narration">{escape(st["narration"])}</p>{audio_html}</section>')
        chapters_html.append(f'<section class="chapter"><h2>{escape(ch["title"])}</h2>'
                             f'{"".join(rows)}</section>')

    final = store.read("final")
    footer = (f'已导出 · final v{final["version"]}' if final
              else "创作中——尚未导出（M4-01 MVP 预览）")

    return f"""<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8"><title>{escape(title)}</title>
<style>{_CSS}</style></head>
<body><div class="page">
<header><h1>{escape(title)}</h1>
<div class="sub">CodeNarrator · 讲解页 MVP · {len(script['content']['chapters'])} 章 · 素材来源：{escape(mat_source)}</div></header>
{''.join(chapters_html)}
{scene_html}
<footer>{footer}</footer>
</div></body></html>"""
