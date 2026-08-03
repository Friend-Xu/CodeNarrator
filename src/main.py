"""CodeNarrator CLI — 最小验证命令（v1 处置后精简，方案书第十一章）。

Agent 编排取代了编译流水线 CLI；这里只保留 M1 端到端验收入口。
"""

import os

import click


@click.group()
def cli():
    """CodeNarrator v2.3 — AI 技术讲解编译器（人机协作工作台）。"""


@cli.command()
@click.option("--live", is_flag=True, help="走真实 LLM（默认模板确定性模式）")
def verify(live):
    """M1 端到端验收：素材 → 脚本 + 每步预览 + 三指标 + Revision Cost。"""
    if not live:
        os.environ["E2E_TEMPLATE"] = "1"
    from scripts.e2e_m1 import main
    return main()


if __name__ == "__main__":
    cli()
