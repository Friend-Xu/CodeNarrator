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

@cli.group()
def review():
    """审查状态查看与单步干预（直接操作 enriched_scenes.json，无需 GUI）。"""
    pass


@review.command("status")
@click.argument("workspace", type=click.Path(exists=True))
@click.option("--flagged", is_flag=True, help="只显示 flagged/fixed 步骤")
def review_status(workspace, flagged):
    """显示每步审查状态（passed/flagged/fixed）。"""
    from src.modules.content_enricher.enricher import load_review_status
    steps = load_review_status(workspace)
    if not steps:
        click.echo("No enriched steps found. Run enrich_content first.")
        return
    for s in steps:
        rev = s.get("review", {})
        status = rev.get("status", "")
        if flagged and status not in ("flagged", "fixed"):
            continue
        marker = {"passed": "✓", "fixed": "↻", "flagged": "!"}.get(status, " ")
        line = f"{marker} {s['step_id']} [{s.get('device', '?')}] {status}"
        if rev.get("reason"):
            line += f"  — {rev['reason'][:80]}"
        click.echo(line)
    flagged_n = sum(1 for s in steps
                    if s.get("review", {}).get("status") == "flagged")
    click.echo(f"\n{len(steps)} steps total, {flagged_n} flagged.")


@review.command("regenerate")
@click.argument("workspace", type=click.Path(exists=True))
@click.argument("step_id")
@click.option("--reason", default="CLI 手动重新生成")
def review_regenerate(workspace, step_id, reason):
    """重新生成单个步骤的设备声明（RizzGen 精确重生成）。"""
    from src.modules.content_enricher.enricher import regenerate_step
    sp = str(Path(workspace) / "scenes" / "scene_plan.json")
    step = regenerate_step(sp, workspace, step_id, reason)
    if step:
        click.echo(f"Regenerated {step_id}: device={step['device']}")
    else:
        click.echo(f"Failed to regenerate {step_id}", err=True)
        raise click.exceptions.Exit(1)


@review.command("pass")
@click.argument("workspace", type=click.Path(exists=True))
@click.argument("step_id")
def review_pass(workspace, step_id):
    """把某步审查状态标记为通过（人工批准）。"""
    from src.modules.content_enricher.enricher import mark_step_passed
    ok = mark_step_passed(workspace, step_id)
    click.echo("OK" if ok else "Failed")


@review.command("update")
@click.argument("workspace", type=click.Path(exists=True))
@click.argument("step_id")
@click.option("--device", required=True, help="设备类型，如 statement/bar/radar")
@click.option("--data", required=True, help="data 字段 JSON 字符串")
@click.option("--title", default="")
def review_update(workspace, step_id, device, data, title):
    """手动修改单步设备声明（经 pydantic 校验后重渲染写回）。"""
    import json as _json
    try:
        payload = _json.loads(data)
    except _json.JSONDecodeError as e:
        click.echo(f"Invalid --data JSON: {e}", err=True)
        raise click.exceptions.Exit(1)
    from src.modules.content_enricher.enricher import update_step_declaration
    try:
        step = update_step_declaration(workspace, step_id, device, payload, title)
    except ValueError as e:
        click.echo(f"Failed: {e}", err=True)
        raise click.exceptions.Exit(1)
    if step:
        click.echo(f"Updated {step_id}: device={step['device']}")
    else:
        click.echo("Failed: enriched_scenes.json not found", err=True)
        raise click.exceptions.Exit(1)


if __name__ == '__main__':
    cli()
