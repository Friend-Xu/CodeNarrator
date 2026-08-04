"""CodeNarrator CLI — 最小验证命令（v1 处置后精简，方案书第十一章）。

Agent 编排取代了编译流水线 CLI；这里保留：
- verify: M1 端到端验收入口
- script: 剧本工作区（A-011）——create（创建+运行）/ resume（checkpoint 恢复）
"""

import json
import os
from pathlib import Path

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


@cli.group()
def script():
    """剧本工作区（A-011）：create / resume / render / audio / timeline / render-execute / compose。"""


@script.command("create")
@click.option("--source", required=True, type=click.Path(exists=True),
              help="输入文件（md/srt/txt）")
@click.option("--workspace", default=None,
              help="工作区目录（缺省 workspace/<文件名>）")
@click.option("--preset", default=None,
              help="创作方向预设 <id>[@version]；缺省 technical_explainer（system_default）")
@click.option("--audit", default=None, type=click.Path(exists=True),
              help="content_audit JSON 路径（可选）")
def script_create(source, workspace, preset, audit):
    """创建剧本工作区并运行管线（preset 解析唯一发生点）。"""
    ws = workspace or str(Path("workspace") / Path(source).stem)
    from src.modules.script_pipeline import ScriptWorkspace
    try:
        result = ScriptWorkspace(ws).create(
            source, preset_ref=preset, audit=_load_audit(audit))
    except ValueError as e:
        raise click.ClickException(str(e))
    _print_workspace_result(result, created=True)


@script.command("resume")
@click.option("--workspace", required=True, help="工作区目录")
@click.option("--audit", default=None, type=click.Path(exists=True),
              help="content_audit JSON 路径（可选）")
def script_resume(workspace, audit):
    """从 checkpoint 恢复剧本管线（消费 config/preset.json，不重新解析）。"""
    from src.modules.script_pipeline import ScriptWorkspace
    try:
        result = ScriptWorkspace(workspace).resume(audit=_load_audit(audit))
    except ValueError as e:
        raise click.ClickException(str(e))
    _print_workspace_result(result, created=False)


@script.command("render")
@click.option("--workspace", required=True, help="工作区目录")
@click.option("--preview", is_flag=True, default=False,
              help="transient preview（scene_plan-only，不要求 scene 确认；默认 confirmed）")
def script_render(workspace, preview):
    """M4-01/02 Render Runtime：enrich → manifest → chapter render。

    默认 confirmed（Render Manifest Input Rule：未确认 scene → 拒绝）；
    --preview 允许 scene_plan-only 临时预览。输出
    renders/manifest.json + renders/<ch>/index.html。preset 从
    config/preset.json 读取（意图事实，不重新解析）。
    """
    from src.modules.script_pipeline import ScriptWorkspace
    try:
        result = ScriptWorkspace(workspace).run_render(
            mode="preview" if preview else "confirmed")
    except ValueError as e:
        raise click.ClickException(str(e))
    print(f"Render Complete: {result.workspace_dir}")
    print(f"Preset: {result.preset.preset_id}@{result.preset.preset_version}")
    print(f"Manifest: {result.manifest_path}")
    print(f"Renders: {result.renders_dir}")
    for ch in result.chapters:
        print(f"  {ch}")
    if result.validation_findings:
        print(f"⚠ manifest validation findings: {len(result.validation_findings)}")


@script.command("audio")
@click.option("--workspace", required=True, help="工作区目录")
def script_audio(workspace):
    """M4-03 Audio Runtime：narration → voice → per-chapter audio artifact。

    输出 audio/artifacts/chapter_<id>.mp3 + audio_manifest（ArtifactStore
    版本化清单，C-044 ④）+ audio/boundaries/chapter_<id>.boundaries.json
    （primary temporal source）。checkpoint 门控：已生成章节跳过，失败
    章节重试。preset 从 config/preset.json 读取（voice_direction 是
    生成输入，不落 script）。
    """
    from src.modules.script_pipeline import ScriptWorkspace
    try:
        result = ScriptWorkspace(workspace).run_audio()
    except ValueError as e:
        raise click.ClickException(str(e))
    print(f"Audio Complete: {result['voice_identity']['voice_id']}"
          f"（provider={result['voice_identity']['provider']}）")
    print(f"Audio Manifest: {workspace}/audio_manifest.json（ArtifactStore 版本化）")
    for ch in result["chapters"]:
        print(f"  {ch['chapter_id']}: {ch['audio_artifact']} ({ch['duration']}s)")
    if result["skipped"]:
        print(f"  skipped（已生成）: {result['skipped']}")
    if result["failed"]:
        print(f"⚠ failed（resume 重试）: {result['failed']}")


@script.command("timeline")
@click.option("--workspace", required=True, help="工作区目录")
def script_timeline(workspace):
    """M4-04 Timeline Assembly：scene/audio/boundaries → Timeline IR v0.1。

    确定性组装（无 LLM）；注册 ArtifactStore artifact "timeline"
    （scene/audio 版本边 → C-036 单跳 stale）；checkpoint timeline_assembly。
    """
    from src.modules.script_pipeline import ScriptWorkspace
    try:
        result = ScriptWorkspace(workspace).run_timeline()
    except ValueError as e:
        raise click.ClickException(str(e))
    print(f"Timeline Complete: {workspace}/timeline.json"
          f"（artifact=timeline, status={result['status']}）")
    for t in result["tracks"]:
        print(f"  {t['type']}: {t['count']} items")
    print(f"Generated From: {len(result['edges'])} edges（scene 版本 + audio_manifest）")


@script.command("render-execute")
@click.option("--workspace", required=True, help="工作区目录")
@click.option("--provider", default="mock",
              help="renderer provider（mock MVP 确定性 | ffmpeg 真实 mp4）")
def script_render_execute(workspace, provider):
    """M4-05 Render Execution：Timeline IR → Render Job → Renderer → Artifact。

    无 timeline → reject（验收 1）；per-chapter checkpoint，失败章节
    resume 只重试（验收 3）；产物注册 ArtifactStore "render_execution"
    （timeline 版本边 → 单跳 stale）。
    """
    from src.modules.script_pipeline import ScriptWorkspace
    try:
        result = ScriptWorkspace(workspace).run_render_execution(
            provider=provider)
    except ValueError as e:
        raise click.ClickException(str(e))
    print(f"Render Execution Complete: {workspace}/{result['artifact']}"
          f"（provider={result['renderer']}, timeline v"
          f"{result['timeline_version']}, status={result['status']}）")
    print(f"Outputs: {workspace}/renders/final/")
    for ch in result["chapters"]:
        print(f"  {ch}")
    if result["skipped"]:
        print(f"  skipped（已渲染）: {result['skipped']}")
    if result["failed"]:
        print(f"⚠ failed（resume 重试）: {result['failed']}")


@script.command("compose")
@click.option("--workspace", required=True, help="工作区目录")
@click.option("--provider", default="mock",
              help="composition provider（mock 确定性 | ffmpeg_concat 真实拼接）")
def script_compose(workspace, provider):
    """M4-06A Final Composition：chapter render artifacts → final media。

    按 Timeline 语义合成（章节序 = timeline 顺序）；不拥有内容决策
    （只消费 timeline + render artifact）；final_artifact 注册
    （timeline + render_execution 版本边 → 单跳 stale）。
    """
    from src.modules.script_pipeline import ScriptWorkspace
    try:
        result = ScriptWorkspace(workspace).run_final_composition(
            provider=provider)
    except ValueError as e:
        raise click.ClickException(str(e))
    print(f"Final Composition Complete: {workspace}/{result['output']}"
          f"（provider={provider}, duration={result['duration']}s,"
          f" status={result['status']}）")
    print(f"Timeline v{result['timeline_version']} + render_execution "
          f"v{result['render_execution_version']} → final_artifact")
    print(f"Chapters: {result['chapters']}")
    print(f"Manifest: {workspace}/renders/final_manifest.json")


@script.command("correct")
@click.option("--workspace", required=True, help="工作区目录")
@click.option("--patch", "patch_id", required=True,
              help="已落盘 patch id（timeline/patches/patch_<seq>.json）")
def script_correct(workspace, patch_id):
    """M5-03 Timeline Correction：Timeline vN + Patch → Timeline vN+1。

    确定性执行器（已确认 Patch，无 LLM）；版本锚点校验（stale patch
    拒绝，不 rebase）；消费状态防重复；apply 只写 timeline →
    render/final 单跳 stale（C-036）。
    """
    from src.modules.script_pipeline import ScriptWorkspace
    try:
        result = ScriptWorkspace(workspace).run_correction(patch_id)
    except ValueError as e:
        raise click.ClickException(str(e))
    print(f"Correction Applied: {workspace}/timeline.json"
          f"（patch={patch_id}, timeline v{result['timeline_version']},"
          f" status={result['status']}）")
    print("Render/Final stale 单跳传播（C-036）；audio/scene/script 不变")


@script.command("quality-signal")
@click.option("--workspace", required=True, help="工作区目录")
def script_quality_signal(workspace):
    """M6-01 Quality Signal Collection：确定性规则 → 异常 Signal。

    观察层（A-026/C-053）：不产生内容决策、不修改 Artifact；5 个
    provider 纯聚合（无排序/无优先级）；signal 归档追加
    quality/signals/signal_<seq>.json。修复权仍属 M5 Correction。
    """
    from src.modules.script_pipeline import ScriptWorkspace
    try:
        result = ScriptWorkspace(workspace).run_quality_signals()
    except ValueError as e:
        raise click.ClickException(str(e))
    print(f"Quality Signals Collected: {workspace}/quality/signals/"
          f"（{result['count']} signals）")
    for s in result["signals"]:
        print(f"  [{s['severity']}] {s['signal_type']} -> "
              f"{s['target']['ref']}"
              f"（source {s['source_artifact']['type']} "
              f"v{s['source_artifact']['version']}）")


def _load_audit(audit: str | None) -> dict | None:
    if not audit:
        return None
    return json.loads(Path(audit).read_text(encoding="utf-8"))


def _print_workspace_result(result, created: bool) -> None:
    print(f"{'Workspace Created' if created else 'Workspace Resumed'}: {result.workspace_dir}")
    print(f"Preset: {result.preset.preset_id}@{result.preset.preset_version}"
          f"（source={result.generation_context.get('source')},"
          f" default={result.default_preset}）")
    print("Pipeline:")
    for stage in ("normalize", "plan_axes", "compile_storyboard"):
        mark = {"done": "✓", "skipped": "–", "pending": "○"}.get(
            result.stages.get(stage, "pending"), "○")
        print(f"  {mark} {stage}")
    print(f"⚠ consistency findings: {len(result.consistency)}")
    print("Artifacts:")
    for v in result.artifacts.values():
        print(f"  {v}")


if __name__ == "__main__":
    cli()
