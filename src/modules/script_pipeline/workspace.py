"""Script Workspace Runtime（A-011）— 剧本生产链正式入口。

ScriptWorkspace = 生命周期层：工作区创建/恢复 + checkpoint + 意图事实落盘。

约束（A-010 延续，用户裁决 2026-08-05）:
- preset 解析只发生一次（create 时），config/preset.json 是意图事实；
  resume 只消费不重解析
- generation_context 是运行态事实（runtime/generation_context.json），
  不是 Artifact（Artifact 内嵌的 gc 保持 A-010 冻结形状）
- checkpoint 支持失败后继续（audio/render 等长任务接入前先立契约）

目录映射（既有模块输出路径保持不变——下游 8 段链按 planning/scenes 消费）:
  source/    = input（normalize 产物）
  config/    = preset.json（解析后的意图快照）
  runtime/   = generation_context.json + checkpoint.json
  planning/  scenes/ = output（project_ir / script / outline / scene_plan）
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from src.models.creative_preset import CreativePreset
from src.modules.script_pipeline.runner import (PresetResolution,
                                                ScriptPipelineRunner)
from src.utils.file_io import read_json, write_json

PIPELINE_VERSION = "A-011"
STAGES = ("normalize", "plan_axes", "compile_storyboard")


@dataclass
class WorkspaceRunResult:
    workspace_dir: str
    preset: CreativePreset
    default_preset: bool
    generation_context: dict
    consistency: list
    artifacts: dict
    stages: dict
    resumed: bool


@dataclass
class RenderResult:
    """M4-01 Render Manifest Runtime 结果（C-041）。"""

    workspace_dir: str
    preset: CreativePreset
    manifest_path: str
    renders_dir: str
    chapters: list
    validation_findings: list
    stages: dict


class ScriptWorkspace:
    """剧本工作区：create（创建并运行）→ resume（从 checkpoint 恢复）。"""

    def __init__(self, workspace_dir: str):
        self.dir = Path(workspace_dir)
        self.runner = ScriptPipelineRunner(str(self.dir))
        self.config_dir = self.dir / "config"
        self.runtime_dir = self.dir / "runtime"
        self.checkpoint_path = self.runtime_dir / "checkpoint.json"

    # ── 生命周期 ──

    def create(self, source_path: str, preset_ref: str | CreativePreset | None = None,
               audit: dict | None = None) -> WorkspaceRunResult:
        """创建工作区并运行全链。preset 解析唯一发生点（create 时一次）。"""
        if self.checkpoint_path.exists():
            raise ValueError(
                f"workspace 已存在（checkpoint 在: {self.checkpoint_path}）——用 resume 恢复")
        self._scaffold()
        res = self.runner.resolve(preset_ref)  # 唯一解析点
        self._write_preset(res.preset)
        gc = self.runner.build_generation_context(res)
        self._write_generation_context(gc, Path(source_path).name)
        return self._run_stages(source_path, audit, res, gc, resumed=False)

    def resume(self, audit: dict | None = None) -> WorkspaceRunResult:
        """从 checkpoint 恢复：消费 config/preset.json（意图事实），不重新解析。"""
        if not self.checkpoint_path.exists():
            raise ValueError("无 checkpoint——先用 create 创建工作区")
        preset = self._read_preset()
        gc = self._read_generation_context()
        res = PresetResolution(preset, bool(gc.get("default_preset", False)))
        source_md = self.dir / "source" / "source.md"
        if not source_md.exists():
            raise ValueError("source/source.md 缺失——工作区不完整，无法恢复")
        return self._run_stages(str(source_md), audit, res, gc, resumed=True)

    def run_render(self, provider=None, review=True, mode="confirmed") -> RenderResult:
        """M4-01 Render Manifest Runtime（C-041）+ M4-02 Manifest Gate（C-042）：
        enrich_content → render_manifest → chapter_render。

        mode:
          confirmed（默认）——MUST consume confirmed scene artifact：
          未 accept 的 step → 明确报错（Render Manifest Input Rule）；
          preview——scene_plan-only transient 预览（不注册资产）。

        preset 从 config/preset.json 读取（A-011 意图事实，不重新解析）。
        manifest 校验为非阻断 gate（findings 打印 warning）。
        """
        if not self.checkpoint_path.exists():
            raise ValueError("无 checkpoint——先用 create 创建工作区")
        preset = self._read_preset()
        ws = self.dir
        scene_plan_path = ws / "scenes" / "scene_plan.json"
        if not scene_plan_path.exists():
            raise ValueError("scenes/scene_plan.json 缺失——先 create/resume 剧本段")
        if mode not in ("confirmed", "preview"):
            raise ValueError(f"未知渲染模式: {mode!r}（confirmed | preview）")
        stages = {}

        from src.modules.chapter_generator.generator import generate_chapters
        from src.modules.content_enricher.enricher import enrich_scenes
        from src.modules.render_manifest import (build_confirmed_manifest,
                                                 build_preview_manifest,
                                                 load_manifest,
                                                 validate_manifest)

        enrich_scenes(str(scene_plan_path), str(ws), provider=provider,
                      review=review, preset=preset.model_dump())
        stages["enrich_content"] = "done"

        if mode == "confirmed":
            from src.core.artifacts import ArtifactStore
            manifest_path = build_confirmed_manifest(
                str(scene_plan_path), str(ws), preset,
                store=ArtifactStore(str(ws)))
        else:
            manifest_path = build_preview_manifest(
                str(scene_plan_path), str(ws), preset)
        stages["render_manifest"] = "done"

        manifest = load_manifest(manifest_path)
        findings = validate_manifest(manifest, str(scene_plan_path), str(ws))
        for f in findings:
            print(f"  ⚠ [manifest] {f['rule']}: {f['message']}")

        renders_dir = ws / "renders"
        _, chapter_manifests = generate_chapters(
            str(scene_plan_path), str(ws),
            render_manifest_path=manifest_path, output_dir=str(renders_dir))
        stages["chapter_render"] = "done"

        return RenderResult(
            workspace_dir=str(ws),
            preset=preset,
            manifest_path=manifest_path,
            renders_dir=str(renders_dir),
            chapters=[m.chapter_id for m in chapter_manifests],
            validation_findings=findings,
            stages=stages,
        )

    def run_audio(self, provider=None) -> dict:
        """M4-03 Audio Runtime（C-043）：narration → voice → per-chapter audio。

        preset 从 config/preset.json 读取（意图事实，voice_direction 是
        生成输入）；checkpoint audio_generate 门控（done skip / failed 重试）。
        """
        if not self.checkpoint_path.exists():
            raise ValueError("无 checkpoint——先用 create 创建工作区")
        preset = self._read_preset()
        from src.modules.audio_runtime.runtime import run_audio
        return run_audio(str(self.dir), provider=provider, preset=preset)

    def run_timeline(self) -> dict:
        """M4-04 Timeline Assembly（A-016/C-044）：scene/audio/boundaries →
        Timeline IR v0.1。

        确定性组装（无 LLM/provider）；注册 ArtifactStore artifact
        "timeline"（scene/audio 版本边 → C-036 单跳 stale）；
        checkpoint timeline_assembly。reconcile：内容不变不 bump 版本。
        """
        if not self.checkpoint_path.exists():
            raise ValueError("无 checkpoint——先用 create 创建工作区")
        from src.modules.timeline_assembly import assemble_timeline
        return assemble_timeline(str(self.dir))

    def run_render_execution(self, provider=None) -> dict:
        """M4-05 Render Execution（A-017/C-045）：timeline → per-chapter
        render → render_execution artifact。

        无 timeline → reject（验收 1）；provider 可替换（mock MVP /
        ffmpeg 真实——只改 render artifact，验收 2）；checkpoint
        render_execution per-chapter（失败 resume 只重试，验收 3）。
        """
        if not self.checkpoint_path.exists():
            raise ValueError("无 checkpoint——先用 create 创建工作区")
        from src.modules.render_execution.runtime import run_render_execution
        return run_render_execution(str(self.dir), provider=provider)

    def run_correction(self, patch_id: str) -> dict:
        """M5-03 Timeline Correction（A-022/C-050）：Timeline vN + Patch → vN+1。

        确定性执行器（无 LLM）；版本锚点校验（stale patch 拒绝，不
        rebase）；消费状态防重复（meta.applied_patches）；apply 只写
        timeline（generated_from 边原样）→ render/final 单跳 stale。
        """
        if not self.checkpoint_path.exists():
            raise ValueError("无 checkpoint——先用 create 创建工作区")
        from src.modules.correction import apply_patch
        from src.services.timeline_patch import load_patch
        return apply_patch(str(self.dir), load_patch(str(self.dir), patch_id))

    def run_quality_signals(self) -> dict:
        """M6-01 Quality Signal Collection（A-026/C-053）：确定性规则 →
        异常 Signal。

        观察层：不产生内容决策、不修改任何 Artifact（仅归档追加
        quality/signals/）；5 个 provider 纯聚合（无排序/无优先级）；
        修复权仍属 M5 Correction Governance。
        """
        if not self.checkpoint_path.exists():
            raise ValueError("无 checkpoint——先用 create 创建工作区")
        from src.modules.quality_signal import collect_signals
        signals = collect_signals(str(self.dir))
        return {"signals": signals, "count": len(signals)}

    def run_final_composition(self, provider=None) -> dict:
        """M4-06A Final Composition（A-018/C-046）：chapter render artifacts
        → final media artifact。

        按 Timeline 语义合成（章节序 = timeline 顺序，非用户任意序）；
        不拥有内容决策（只消费 timeline + render artifact，验收 4）；
        final_artifact 注册（timeline + render_execution 版本边 →
        单跳 stale）；checkpoint composition 单阶段。
        """
        if not self.checkpoint_path.exists():
            raise ValueError("无 checkpoint——先用 create 创建工作区")
        from src.modules.final_composition.runtime import run_final_composition
        return run_final_composition(str(self.dir), provider=provider)

    def change_preset(self, preset_ref: str | CreativePreset | None) -> WorkspaceRunResult:
        """换预设 = 新意图（A-012）：重新解析 → 重写意图事实 → 重置
        plan_axes/compile checkpoint → 全链重跑。normalize 保留（源不变）。"""
        if not self.checkpoint_path.exists():
            raise ValueError("无 checkpoint——先用 create 创建工作区")
        res = self.runner.resolve(preset_ref)
        self._write_preset(res.preset)
        gc = self.runner.build_generation_context(res)
        self._write_generation_context(gc, self._read_input_source())
        # 源不变：normalize 保留，plan_axes 起重跑
        self._save_checkpoint({"normalize": "done"})
        source_md = self.dir / "source" / "source.md"
        if not source_md.exists():
            raise ValueError("source/source.md 缺失——工作区不完整")
        return self._run_stages(str(source_md), None, res, gc, resumed=False)

    # ── 阶段编排（checkpoint 门控）──

    def _run_stages(self, source_path: str, audit: dict | None,
                    res: PresetResolution, gc: dict, resumed: bool
                    ) -> WorkspaceRunResult:
        cp = self._load_checkpoint()
        stages = {}

        # Stage 1 normalize
        if cp.get("normalize") == "done" and (self.dir / "source" / "source.md").exists():
            source_md = str(self.dir / "source" / "source.md")
            stages["normalize"] = "skipped"
        else:
            source_md = self.runner.stage_normalize(source_path)
            cp["normalize"] = "done"
            self._save_checkpoint(cp)
            stages["normalize"] = "done"

        # Stage 2 plan_axes（含 consistency check）
        if cp.get("plan_axes") == "done":
            ir_path = str(self.dir / "planning" / "project_ir.json")
            consistency = self.runner.run_consistency_check(ir_path, res.preset.model_dump())
            stages["plan_axes"] = "skipped"
        else:
            ir_path, consistency = self.runner.stage_plan_axes(
                source_md, audit, res.preset, gc)
            cp["plan_axes"] = "done"
            self._save_checkpoint(cp)
            stages["plan_axes"] = "done"

        # Stage 3 compile_storyboard
        if cp.get("compile_storyboard") == "done":
            stages["compile_storyboard"] = "skipped"
        else:
            self.runner.stage_compile(ir_path, res.preset, gc)
            cp["compile_storyboard"] = "done"
            self._save_checkpoint(cp)
            stages["compile_storyboard"] = "done"

        ws = self.dir
        return WorkspaceRunResult(
            workspace_dir=str(ws),
            preset=res.preset,
            default_preset=res.default_preset,
            generation_context=gc,
            consistency=consistency,
            artifacts={
                "project_ir": str(ws / "planning" / "project_ir.json"),
                "scene_plan": str(ws / "scenes" / "scene_plan.json"),
                "script": str(ws / "planning" / "script.json"),
                "outline": str(ws / "planning" / "outline.json"),
            },
            stages=stages,
            resumed=resumed,
        )

    # ── checkpoint ──

    def _load_checkpoint(self) -> dict:
        if self.checkpoint_path.exists():
            return dict(read_json(str(self.checkpoint_path)).get("stages", {}))
        return {}

    def _save_checkpoint(self, stages: dict) -> None:
        write_json(str(self.checkpoint_path), {
            "pipeline": "script",
            "pipeline_version": PIPELINE_VERSION,
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "stages": stages,
        })

    # ── 意图事实落盘（config + runtime）──

    def _scaffold(self) -> None:
        for d in ("config", "runtime"):
            (self.dir / d).mkdir(parents=True, exist_ok=True)

    def _write_preset(self, preset: CreativePreset) -> None:
        write_json(str(self.config_dir / "preset.json"), preset.model_dump())

    def _read_preset(self) -> CreativePreset:
        return CreativePreset.model_validate(
            read_json(str(self.config_dir / "preset.json")))

    def _write_generation_context(self, gc: dict, input_source: str) -> None:
        write_json(str(self.runtime_dir / "generation_context.json"), {
            "pipeline": "script",
            "pipeline_version": PIPELINE_VERSION,
            "input_source": input_source,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "preset": gc["preset"],
            "preset_source": gc["source"],
            "default_preset": gc["default_preset"],
        })

    def _read_input_source(self) -> str:
        data = read_json(str(self.runtime_dir / "generation_context.json"))
        return data.get("input_source", "")

    def _read_generation_context(self) -> dict:
        data = read_json(str(self.runtime_dir / "generation_context.json"))
        return {
            "preset": data["preset"],
            "source": data["preset_source"],  # 还原 A-010 gc 冻结形状
            "default_preset": data["default_preset"],
        }
