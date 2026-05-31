"""Pipeline execution engine.

Supports: run | resume | dry_run | validate_only
"""

from dataclasses import dataclass, field
from typing import Callable, Optional
from pathlib import Path

try:
    from rich.console import Console
    console = Console()
    HAS_RICH = True
except ImportError:
    HAS_RICH = False

from src.pipeline.state_manager import ProjectStateManager


@dataclass
class PipelineState:
    workspace_dir: str = ''
    input_path: str = ''
    project_id: str = ''
    source_md_path: str = ''
    source_meta_path: str = ''
    script_json_path: str = ''
    outline_json_path: str = ''
    scene_plan_path: str = ''
    chapters_dir: str = ''
    audio_dir: str = ''
    output_video_path: str = ''
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    mode: str = 'run'

    def add_error(self, msg):
        self.errors.append(msg)
    def add_warning(self, msg):
        self.warnings.append(msg)
    def has_errors(self):
        return bool(self.errors)


class PipelineRunner:
    def __init__(self, stages):
        self.stages = stages

    def run(self, state):
        for name, fn in self.stages:
            sm = ProjectStateManager(state.workspace_dir)
            if state.mode == 'resume' and sm.is_stage_completed(name):
                print(f'[SKIP] {name}')
                continue
            if state.mode == 'dry_run':
                print(f'[DRY_RUN] {name}')
                continue
            print(f'\n==> Stage: {name}')
            try:
                state = fn(state)
                sm.complete_stage(name)
                print(f'OK: {name}')
            except Exception as e:
                state.add_error(f'[{name}] {type(e).__name__}: {e}')
                sm.add_error(str(e))
                print(f'FAIL: {name} - {e}')
                break
        return state


def run_pipeline(input_path, workspace_dir='workspace', stages=None, mode='run', theme='dark-tech'):
    if stages is None:
        stages = ['normalize', 'plan_script', 'build_scene', 'enrich_content', 'generate_chapters', 'generate_audio', 'render_video', 'validate']
    pn = Path(input_path).stem
    ws = Path(workspace_dir) / pn
    ws.mkdir(parents=True, exist_ok=True)
    state = PipelineState(
        workspace_dir=str(ws), input_path=input_path, project_id=pn,
        source_md_path=str(ws / 'source' / 'source.md'),
        source_meta_path=str(ws / 'source' / 'source_meta.json'),
        script_json_path=str(ws / 'planning' / 'script.json'),
        outline_json_path=str(ws / 'planning' / 'outline.json'),
        scene_plan_path=str(ws / 'scenes' / 'scene_plan.json'),
        chapters_dir=str(ws / 'chapters'), audio_dir=str(ws / 'audio'),
        output_video_path=str(ws / 'renders' / 'final' / 'final.mp4'), mode=mode)
    stage_fns = _build_stages(theme)
    selected = [(name, stage_fns[name]) for name in stages if name in stage_fns]
    runner = PipelineRunner(selected)
    return runner.run(state)


def _build_stages(theme='dark-tech'):
    def _normalize(state):
        from src.modules.input_normalizer import normalize
        src, meta = normalize(state.input_path, state.workspace_dir)
        state.source_md_path = src
        state.source_meta_path = meta
        return state

    def _plan_script(state):
        from src.modules.script_planner import plan_script
        sj, oj = plan_script(state.source_md_path, state.workspace_dir)
        state.script_json_path = sj
        state.outline_json_path = oj
        return state

    def _build_scene(state):
        from src.modules.scene_builder import build_scene_plan
        sp = build_scene_plan(state.script_json_path, state.outline_json_path, state.workspace_dir)
        state.scene_plan_path = sp
        return state

    def _enrich_content(state):
        from src.modules.content_enricher import enrich_scenes
        enrich_scenes(state.scene_plan_path, state.workspace_dir)
        return state

    def _generate_chapters(state):
        from src.modules.chapter_generator import generate_chapters
        cd, ms = generate_chapters(state.scene_plan_path, state.workspace_dir, theme=theme)
        state.chapters_dir = cd
        return state

    def _generate_audio(state):
        from src.modules.audio_pipeline import synthesize_audio
        from src.modules.audio_pipeline.synthesizer import EdgeTTSClient
        from src.utils.prompt_loader import load_prompt
        persona = load_prompt("persona.md")
        voice = "zh-CN-YunxiNeural"
        for line in persona.split(chr(10)):
            if line.startswith("- voice:"):
                voice = line.split(":", 1)[1].strip()
                break
        tts = EdgeTTSClient(voice=voice)
        synthesize_audio(state.script_json_path, state.workspace_dir, tts_client=tts)
        return state

    def _render_video(state):
        from src.modules.render_export import export_video
        export_video(state.chapters_dir, state.output_video_path, audio_dir=state.audio_dir)
        return state

    def _validate(state):
        from pathlib import Path
        from src.modules.validation import validate_chapter, validate_scene_plan
        # Chapter-level checks
        cd = Path(state.chapters_dir)
        if cd.is_dir():
            for ch_dir in sorted(cd.iterdir()):
                if ch_dir.is_dir():
                    result = validate_chapter(str(ch_dir))
                    if not result['passed']:
                        for issue in result['issues']:
                            state.add_warning(f'{ch_dir.name}: {issue}')
        # Slideshow risk scoring
        sr = validate_scene_plan(state.workspace_dir)
        if sr['score'] > 0:
            print(f"  Slideshow risk: {sr['risk_level']} (score={sr['score']})")
            for issue in sr['issues']:
                state.add_warning(f'[slideshow] {issue}')
        return state

    return {
        'normalize': _normalize,
        'plan_script': _plan_script,
        'build_scene': _build_scene,
        'enrich_content': _enrich_content,
        'generate_chapters': _generate_chapters,
        'generate_audio': _generate_audio,
        'render_video': _render_video,
        'validate': _validate,
    }
