"""CodeNarrator CLI — remote controller for the daemon (GUI + HTTP API).

All commands send HTTP requests to localhost:18999.
The daemon (GUI process) must be running first.
"""

import json
import sys
import time
import click
import httpx

API = "http://127.0.0.1:18999"


def _get(path, **params):
    try:
        r = httpx.get(f"{API}{path}", params=params, timeout=10)
        return r.json()
    except httpx.ConnectError:
        click.echo("Error: Daemon not running. Start the GUI first.", err=True)
        sys.exit(1)


def _post(path, body=None):
    try:
        r = httpx.post(f"{API}{path}", json=body or {}, timeout=10)
        return r.json()
    except httpx.ConnectError:
        click.echo("Error: Daemon not running. Start the GUI first.", err=True)
        sys.exit(1)


@click.group()
def cli():
    """CodeNarrator — remote control for the narrative compilation workbench."""
    pass


@cli.command()
@click.option("--compact", is_flag=True, help="Single-line JSON output")
def status(compact):
    """Show current project status (stage, page, selection, outputs)."""
    data = _get("/status")
    if compact:
        click.echo(json.dumps(data, ensure_ascii=False))
    else:
        click.echo(json.dumps(data, ensure_ascii=False, indent=2))


@cli.command()
@click.argument("input_path", type=click.Path(exists=True))
@click.option("--workspace", "-w", default="workspace")
@click.option("--theme", "-t", default="gentleman")
@click.option("--mode", "-m", default="run", type=click.Choice(["run", "resume", "dry_run"]))
def run(input_path, workspace, theme, mode):
    """Start full pipeline on INPUT_PATH."""
    result = _post("/run", {
        "input_path": input_path,
        "workspace_dir": workspace,
        "theme": theme,
        "mode": mode,
    })
    click.echo(f"Job started: {result['job_id']}")
    click.echo("Use 'codenarrator logs --follow' to watch progress.")


@cli.command()
@click.argument("stage")
@click.argument("input_path", type=click.Path(exists=True))
@click.option("--workspace", "-w", default="workspace")
@click.option("--theme", "-t", default="gentleman")
def run_stage(stage, input_path, workspace, theme):
    """Run a single STAGE (e.g. plan_axes, generate_chapters)."""
    result = _post(f"/run/{stage}", {
        "input_path": input_path,
        "theme": theme,
    })
    click.echo(f"Job started: {result['job_id']}")


@cli.command()
def stop():
    """Stop the currently running job."""
    result = _post("/stop")
    click.echo("Stop signal sent." if result.get("ok") else "Failed.")


@cli.command()
@click.option("--tail", default=30, help="Number of recent entries")
@click.option("--follow", "-f", is_flag=True, help="Poll for new entries")
def logs(tail, follow):
    """Show recent log entries. Use --follow to tail."""
    seen = 0
    while True:
        entries = _get("/logs", tail=tail)
        for e in entries[seen:]:
            marker = {"stage": "→", "error": "✗", "info": " "}.get(e["level"], " ")
            click.echo(f"{marker} [{e['stage']}] {e['message']}" if e["stage"] else f"{marker} {e['message']}")
        seen = len(entries)
        if not follow:
            break
        time.sleep(1)


@cli.command()
@click.argument("job_id", required=False)
def job(job_id):
    """Show job status. If JOB_ID omitted, shows current job."""
    data = _get(f"/jobs/{job_id}" if job_id else "/jobs/")
    click.echo(json.dumps(data, ensure_ascii=False, indent=2))


@cli.command()
@click.argument("node_id")
def select(node_id):
    """Select a narrative node by ID in the GUI."""
    _post(f"/select/node/{node_id}")
    click.echo(f"Selected node: {node_id}")


@cli.command()
@click.argument("chapter_id")
def select_chapter(chapter_id):
    """Select a chapter by ID in the GUI."""
    _post(f"/select/chapter/{chapter_id}")
    click.echo(f"Selected chapter: {chapter_id}")


@cli.command(name="review-status")
@click.option("--flagged", is_flag=True, help="Only show flagged/fixed steps")
def review_status(flagged):
    """Show per-step review status (审查状态)."""
    data = _get("/review")
    steps = data.get("steps", [])
    if not steps:
        click.echo("No enriched steps found. Run enrich_content first.")
        return
    for s in steps:
        rev = s.get("review", {})
        status = rev.get("status", "")
        if flagged and status not in ("flagged", "fixed"):
            continue
        marker = {"passed": "✓", "fixed": "↻", "flagged": "!"}.get(status, " ")
        line = f"{marker} {s['step_id']} [{s.get('device','?')}] {status}"
        if rev.get("reason"):
            line += f"  — {rev['reason'][:80]}"
        click.echo(line)
    flagged_n = sum(1 for s in steps
                    if s.get("review", {}).get("status") == "flagged")
    click.echo(f"\n{len(steps)} steps total, {flagged_n} flagged.")


@cli.command(name="step-regenerate")
@click.argument("step_id")
@click.option("--reason", default="CLI 手动重新生成")
def step_regenerate(step_id, reason):
    """Regenerate a single step's device declaration."""
    result = _post("/steps/regenerate", {"step_id": step_id, "reason": reason})
    if "step" in result:
        s = result["step"]
        click.echo(f"Regenerated {step_id}: device={s['device']}")
    else:
        click.echo(f"Failed: {result.get('error', 'unknown')}", err=True)


@cli.command(name="step-pass")
@click.argument("step_id")
def step_pass(step_id):
    """Mark a step's review as passed (人工批准)."""
    result = _post("/steps/pass", {"step_id": step_id})
    click.echo("OK" if result.get("ok") else "Failed")


@cli.command(name="step-update")
@click.argument("step_id")
@click.option("--device", required=True, help="Device type, e.g. statement/bar")
@click.option("--data", required=True, help="JSON string of data fields")
@click.option("--title", default="")
def step_update(step_id, device, data, title):
    """Manually set a step's device declaration."""
    try:
        payload = json.loads(data)
    except json.JSONDecodeError as e:
        click.echo(f"Invalid --data JSON: {e}", err=True)
        sys.exit(1)
    result = _post("/steps/update", {
        "step_id": step_id, "device": device, "data": payload, "title": title,
    })
    if "step" in result:
        click.echo(f"Updated {step_id}: device={result['step']['device']}")
    else:
        click.echo(f"Failed: {result.get('error', 'unknown')}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    cli()
