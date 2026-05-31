"""Create scene builder module."""
import os
base = r"D:\Workspace\CodeNarrator"
with open(os.path.join(base, "src/modules/scene_builder/builder.py"), "w", encoding="utf-8") as f:
    f.write("""\\"\\"\\"Scene Builder - script + outline -> scene_plan.json.\\"\\"\\"
from pathlib import Path
from src.llm.factory import create_provider
from src.models.script import Script
from src.models.outline import Outline
from src.models.scene import ScenePlan, SceneChapter, SceneStep, SceneAssets
from src.utils.file_io import read_json, write_json
from src.utils.json_parser import parse_json
from src.models.errors import SceneError

SYSTEM_PROMPT = \\"\\"\\"You are a visual storyboard designer. Convert narration script + outline into scene plan.

Output JSON only:
{\\"chapters\\": [{\\"chapter_id\\": \\"ch_01\\", \\"theme\\": \\"dark-tech\\", \\"steps\\": [{\\"step_id\\": \\"ch_01_s01\\", \\"type\\": \\"text\\", \\"title\\": \\"Step\\", \\"layout\\": \\"full\\", \\"narration_ref\\": \\"n_001\\", \\"assets\\": {\\"images\\":[],\\"code_blocks\\":[],\\"icons\\":[]}, \\"transition\\": \\"fade\\", \\"duration_sec\\": 10}]}]}

Rules: one step per sentence. type: text|code|diagram|animation. layout: full|two_column|split|overlay. Output in Chinese.\\"\\"\\"

def build_scene_plan(script_json_path, outline_json_path, workspace_dir, provider=None, max_retries=3):
    if provider is None: provider = create_provider()
    script = Script(**read_json(script_json_path))
    outline = Outline(**read_json(outline_json_path))
    user = f\\"## Script\\\\n\\\\n{_st(script)}\\\\n\\\\n## Outline\\\\n\\\\n{_ot(outline)}\\\\n\\\\nJSON only.\\"
    last_err = None
    for a in range(max_retries):
        try:
            resp = provider.chat(messages=[{\\"role\\":\\"user\\",\\"content\\":user}], system=SYSTEM_PROMPT, max_tokens=8192)
            data = parse_json(resp)
            if not data: raise SceneError(\\"Empty JSON\\", attempts=a+1)
            plan = _build(data)
            if not plan.chapters: raise SceneError(\\"No chapters\\", attempts=a+1)
            ws = Path(workspace_dir) / \\"scenes\\"; ws.mkdir(parents=True, exist_ok=True)
            sp = str(ws / \\"scene_plan.json\\")
            write_json(sp, plan.model_dump())
            for ch in plan.chapters: print(f\\"  {ch.chapter_id}: {len(ch.steps)} steps\\")
            return sp
        except SceneError: last_err = SceneError(\\"Scene failed\\", attempts=a+1)
        except Exception as e: last_err = SceneError(f\\"LLM: {e}\\", attempts=a+1)
        if a < max_retries - 1: print(f\\"  Retry {a+2}/{max_retries}...\\")
    raise last_err or SceneError(\\"Max retries exceeded\\")

def _st(script):
    lines=[];
    for s in script.sections:
        lines.append(f\\"## {s.title}\\");
        for n in s.narration: lines.append(f\\"- [{n.id}] ({n.target_seconds}s) {n.text}\\")
    return \\"\\\\n\\".join(lines)

def _ot(outline):
    lines=[];
    for c in outline.chapters:
        lines.append(f\\"## {c.chapter_id}: {c.title}\\\\n  Goal: {c.goal}\\");
        for s in c.steps: lines.append(f\\"  - {s.step_id}: ref={s.narration_ref} goal={s.visual_goal}\\")
    return \\"\\\\n\\".join(lines)

def _build(data):
    chs_raw = data.get(\\"chapters\\", [data]) if isinstance(data, dict) else []
    chs=[]
    for c in chs_raw:
        ss_raw=c.get(\\"steps\\",[]); cid=c.get(\\"chapter_id\\",f\\"ch_{len(chs)+1:02d}\\")
        ss=[]
        for i,s in enumerate(ss_raw):
            ar=s.get(\\"assets\\",{})
            ss.append(SceneStep(step_id=s.get(\\"step_id\\",f\\"{cid}_s{i:02d}\\"),type=s.get(\\"type\\",\\"text\\"),title=s.get(\\"title\\",f\\"Step {i+1}\\"),layout=s.get(\\"layout\\",\\"full\\"),narration_ref=s.get(\\"narration_ref\\",\\"\\"),assets=SceneAssets(images=ar.get(\\"images\\",[]),code_blocks=ar.get(\\"code_blocks\\",[]),icons=ar.get(\\"icons\\",[])),transition=s.get(\\"transition\\",\\"fade\\"),duration_sec=s.get(\\"duration_sec\\",10)))
        chs.append(SceneChapter(chapter_id=cid,theme=c.get(\\"theme\\",\\"dark-tech\\"),steps=ss))
    return ScenePlan(scene_plan_id=\\"scene_001\\",chapters=chs)
""")
print("Module 3 done")
