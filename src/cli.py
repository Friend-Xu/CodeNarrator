"""CLI pipeline for AI Technical Presentation Compiler."""

import sys
from pathlib import Path
import click
from src.pipeline.runner import PipelineRunner, PipelineState
from src.models.errors import PipelineError, ConfigError


@click.group()
def main():
    """AI Technical Presentation Compiler."""


@main.command()
@click.argument("repo_url")
@click.option("--audience", default="developer",
              type=click.Choice(["developer", "beginner", "researcher", "investor", "product-demo"]),
              help="Target audience")
@click.option("--output-dir", default="output", help="Output directory")
@click.option("--branch", default=None, help="Git branch")
@click.option("--language", default="zh-CN", help="Presentation language")
@click.option("--theme", default="dark-tech",
              type=click.Choice(["dark-tech", "light-minimal", "academic", "corporate"]),
              help="Visual theme")
@click.option("--skip-collect", is_flag=True)
@click.option("--skip-understanding", is_flag=True)
@click.option("--skip-planning", is_flag=True)
@click.option("--skip-building", is_flag=True)
def compile(repo_url, audience, output_dir, branch, language, theme,
            skip_collect, skip_understanding, skip_planning, skip_building):
    """Compile a GitHub repo into a presentation."""

    state = PipelineState(
        repo_url=repo_url,
        audience=audience,
        language=language,
        theme=theme,
        branch=branch,
        output_dir=output_dir,
        skip_collect=skip_collect,
        skip_understanding=skip_understanding,
        skip_planning=skip_planning,
        skip_building=skip_building,
    )

    try:
        runner = PipelineRunner()
        success, state = runner.run(state)
    except ConfigError as e:
        click.echo(f"Configuration error: {e}", err=True)
        raise SystemExit(1)
    except PipelineError as e:
        click.echo(f"[{e.phase}] {e}", err=True)
        if e.cause:
            click.echo(f"  Caused by: {e.cause}", err=True)
        raise SystemExit(2)

    if not success:
        click.echo("Pipeline failed. See errors above.", err=True)
        raise SystemExit(2)

    total = sum(state.stage_times.values())
    print()
    print(f"Total time: {total:.1f}s")
    print(f"Output: {Path(output_dir).resolve()}")
    if state.warnings:
        print(f"Warnings ({len(state.warnings)}):")
        for w in state.warnings:
            print(f"  - {w}")


if __name__ == "__main__":
    main()
