"""Script Pipeline Runner — 剧本段唯一执行入口（A-010 Phase 1）。

生命周期: normalize → preset resolve → plan_axes → compile_storyboard
→ script artifacts（project_ir / scene_plan / script / outline）。

实现约束（C-039 补充，用户裁决 2026-08-05）:
Runner 是 CreativePreset 的唯一入口解析点——任何下游模块禁止
自行读取 preset registry。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from src.models.creative_preset import CreativePreset
from src.models.narrative_ir import ProjectIR
from src.modules.axis_planner.planner import plan_axes
from src.modules.consistency_check import check_consistency
from src.modules.input_normalizer.normalizer import normalize
from src.modules.preset_registry import DEFAULT_PRESET_ID, PresetRegistry
from src.modules.storyboard_compiler.compiler import compile_project
from src.utils.file_io import read_json, write_json


def parse_preset_ref(ref: str) -> tuple[str, int | None]:
    """解析 '<id>[@version]' → (id, version | None)；非法格式拒绝。"""
    if not ref or not ref.strip():
        raise ValueError("preset 引用为空（格式: <id>[@version]）")
    ref = ref.strip()
    if "@" in ref:
        pid, _, ver = ref.partition("@")
        if not pid or not ver.isdigit():
            raise ValueError(f"非法 preset 引用: {ref!r}（格式: <id>[@version]）")
        return pid, int(ver)
    return ref, None


@dataclass
class PresetResolution:
    """Runner 解析结果。default=True 表示系统默认（C-030 system_default 语义，
    不是 AI 选择、不是 user_selected）。"""

    preset: CreativePreset
    default_preset: bool


@dataclass
class ScriptPipelineResult:
    source_md_path: str
    project_ir_path: str
    scene_plan_path: str
    script_path: str
    outline_path: str
    preset: CreativePreset
    default_preset: bool
    generation_context: dict
    consistency: list[dict] = field(default_factory=list)


class ScriptPipelineRunner:
    """剧本段执行入口：预设解析唯一发生地 + 生命周期编排。"""

    def __init__(self, workspace_dir: str, registry: PresetRegistry | None = None):
        self.workspace_dir = workspace_dir
        self.registry = registry or PresetRegistry(workspace_dir)

    def resolve(self, preset_ref: str | CreativePreset | None) -> PresetResolution:
        """唯一解析点：str（id[@version]）经 registry 解析；对象直接用；
        None → 系统默认（technical_explainer）。未知 id → 明确报错不 fallback。"""
        if preset_ref is None:
            return PresetResolution(self.registry.get(DEFAULT_PRESET_ID), True)
        if isinstance(preset_ref, CreativePreset):
            return PresetResolution(preset_ref, False)
        pid, version = parse_preset_ref(preset_ref)
        return PresetResolution(self.registry.get(pid, version), False)

    @staticmethod
    def build_generation_context(res: PresetResolution) -> dict:
        return {
            "preset": {"id": res.preset.preset_id, "version": res.preset.preset_version},
            "source": res.preset.source.value,
            "default_preset": res.default_preset,
        }

    def run_consistency_check(self, ir_path: str, preset: dict) -> list[dict]:
        """Intent vs 产出检查（A-010 Phase 3）：findings 写入 project_ir.json
        metadata.consistency（可审计），非阻断。"""
        ir = ProjectIR(**read_json(ir_path))
        findings = check_consistency(ir, preset)
        if findings:
            data = read_json(ir_path)
            data.setdefault("metadata", {})["consistency"] = findings
            write_json(ir_path, data)
            for f in findings:
                print(f"  ⚠ [consistency] {f['rule']} {f['node_id']}: {f['message']}")
        return findings

    # ── 阶段级执行（A-011 checkpoint 前置）──

    def stage_normalize(self, source_path: str) -> str:
        """Stage 1: 输入归一。返回 source_md 路径。"""
        source_md, _ = normalize(source_path, self.workspace_dir)
        return source_md

    def stage_plan_axes(self, source_md: str, audit: dict | None,
                        preset: CreativePreset, generation_context: dict
                        ) -> tuple[str, list[dict]]:
        """Stage 2: 三轴叙事生成 + Intent 一致性检查。返回 (ir_path, findings)。"""
        ir_path = plan_axes(source_md, self.workspace_dir, audit=audit,
                            preset=preset, generation_context=generation_context)
        consistency = self.run_consistency_check(ir_path, preset.model_dump())
        return ir_path, consistency

    def stage_compile(self, ir_path: str, preset: CreativePreset,
                      generation_context: dict) -> tuple[str, str, str]:
        """Stage 3: storyboard 编译。返回 (scene_plan, script, outline) 路径。"""
        scene_plan_path = compile_project(ir_path, self.workspace_dir,
                                          generation_context=generation_context,
                                          preset=preset.model_dump())
        ws = Path(self.workspace_dir)
        return (scene_plan_path,
                str(ws / "planning" / "script.json"),
                str(ws / "planning" / "outline.json"))

    def run(self, source_path: str, audit: dict | None = None,
            preset_ref: str | CreativePreset | None = None) -> ScriptPipelineResult:
        """执行剧本段全链：normalize → resolve → plan_axes → compile_storyboard。"""
        print("  [script-pipeline] start")
        res = self.resolve(preset_ref)  # 唯一解析点
        gc = self.build_generation_context(res)

        source_md = self.stage_normalize(source_path)
        print("  [script-pipeline] normalize complete")

        ir_path, consistency = self.stage_plan_axes(source_md, audit, res.preset, gc)
        print("  [script-pipeline] axis planned")

        scene_plan_path, script_path, outline_path = self.stage_compile(
            ir_path, res.preset, gc)
        print("  [script-pipeline] storyboard compiled")

        ws = Path(self.workspace_dir)
        result = ScriptPipelineResult(
            source_md_path=source_md,
            project_ir_path=ir_path,
            scene_plan_path=scene_plan_path,
            script_path=script_path,
            outline_path=outline_path,
            preset=res.preset,
            default_preset=res.default_preset,
            generation_context=gc,
            consistency=consistency,
        )
        print(f"  [script-pipeline] artifacts written"
              f"（preset={res.preset.preset_id} v{res.preset.preset_version},"
              f" default={res.default_preset}）")
        return result
