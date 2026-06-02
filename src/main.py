"""CodeNarrator CLI - AI Article to Video Pipeline."""
import click
from pathlib import Path

@click.group()
def cli():
    """CodeNarrator 0.1.0 - Article to Video Pipeline"""
    pass

@cli.command()
@click.argument('input_path', type=click.Path(exists=True))
@click.option('--workspace', '-w', default='workspace')
@click.option('--theme', '-t', default='gentleman', type=click.Choice(['gentleman', 'apple-minimal', 'dark-tech', 'light-minimal', 'academic', 'corporate']))
@click.option('--mode', '-m', default='run', type=click.Choice(['run', 'resume', 'dry_run']))
@click.option('--stage', '-s', 'stages', multiple=True, help='Run specific stages (repeatable)')
def compile(input_path, workspace, theme, mode, stages):
    """Full pipeline: article -> narration + chapters webpage."""
    pn = Path(input_path).stem
    ws = Path(workspace) / pn
    ws.mkdir(parents=True, exist_ok=True)

    print(f'CodeNarrator v0.1.0')
    print(f'Input: {input_path}')
    print(f'Workspace: {ws}')

    from src.pipeline import run_pipeline
    stage_list = list(stages) if stages else None
    state = run_pipeline(input_path, workspace, stages=stage_list, mode=mode, theme=theme)

    if state.errors:
        print(f'\nErrors ({len(state.errors)}):')
        for e in state.errors:
            print(f'  {e}')
    if state.warnings:
        print(f'\nWarnings ({len(state.warnings)}):')
        for w in state.warnings:
            print(f'  {w}')

    print(f'\nDone! Output: {state.chapters_dir}')

if __name__ == '__main__':
    cli()
