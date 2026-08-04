"""PresetRegistry — CreativePreset 存取（C-039 / A-010）。

接口冻结: get(id, version) / list_available() / save_workspace_preset()。
存储未冻结: builtin 代码内置；workspace 快照存 <ws>/presets/<id>_v<v>.json。
规则:
- 未知 preset_id → 明确报错，不静默回退默认
- 同 id 同版本已存在 → 拒绝覆盖（版本 = 快照身份）
- workspace 保存强制 source=workspace；有基准必填 created_from（schema 层校验）
"""

from __future__ import annotations

from pathlib import Path

from src.models.creative_preset import CreativePreset, PresetSource
from src.utils.file_io import read_json, write_json

DEFAULT_PRESET_ID = "technical_explainer"

BUILTIN_PRESETS: list[CreativePreset] = [
    CreativePreset(
        preset_id="technical_explainer", preset_version=1, source="builtin",
        display={"name": "技术教程"},
        narrative_direction={
            "audience_level": "beginner", "tone": "clear", "pacing": "medium",
            "hook_strategy": "problem_first", "information_density": "medium",
            "sentence_style": "short", "analogy": True, "example_frequency": "medium",
        },
        visual_direction={
            "color_system": "light", "typography": "mono", "layout": "split",
            "motion_language": "subtle", "illustration_style": "diagram",
        },
        rendering_defaults={
            "subtitle_style": "bottom", "transition_style": "fade",
            "bgm_direction": "none",
        },
        voice_direction={
            "style": "warm", "speed": "medium", "emotion": "neutral",
        },
    ),
    CreativePreset(
        preset_id="documentary_story", preset_version=1, source="builtin",
        display={"name": "纪录片叙事"},
        narrative_direction={
            "audience_level": "intermediate", "tone": "calm", "pacing": "slow",
            "hook_strategy": "story_first", "information_density": "low",
            "sentence_style": "medium", "analogy": True, "example_frequency": "low",
        },
        visual_direction={
            "color_system": "dark", "typography": "serif", "layout": "fullscreen",
            "motion_language": "static", "illustration_style": "abstract",
        },
        rendering_defaults={
            "subtitle_style": "highlighted", "transition_style": "fade",
            "bgm_direction": "ambient",
        },
        voice_direction={
            "style": "calm", "speed": "slow", "emotion": "neutral",
        },
    ),
    CreativePreset(
        preset_id="casual_creator", preset_version=1, source="builtin",
        display={"name": "口语随讲"},
        narrative_direction={
            "audience_level": "beginner", "tone": "warm", "pacing": "fast",
            "hook_strategy": "question_first", "information_density": "medium",
            "sentence_style": "short", "analogy": True, "example_frequency": "high",
        },
        visual_direction={
            "color_system": "vivid", "typography": "system", "layout": "card",
            "motion_language": "dynamic", "illustration_style": "screenshot",
        },
        rendering_defaults={
            "subtitle_style": "bottom", "transition_style": "slide",
            "bgm_direction": "energetic",
        },
        voice_direction={
            "style": "warm", "speed": "fast", "emotion": "excited",
        },
    ),
]


class PresetRegistry:
    """CreativePreset 存取：builtin 只读 + workspace 可保存（用户快照优先）。"""

    def __init__(self, workspace_dir: str | None = None):
        self.workspace_dir = workspace_dir

    # ── 查询 ──

    def get(self, preset_id: str, version: int | None = None) -> CreativePreset:
        """解析 preset：builtin + workspace 合并；workspace 同 id 优先（用户覆盖）。"""
        candidates = [p for p in self.list_available() if p.preset_id == preset_id]
        if not candidates:
            raise ValueError(
                f"未知预设: {preset_id!r}（可用: {sorted({p.preset_id for p in self.list_available()})}）")
        if version is not None:
            for p in sorted(candidates, key=lambda p: p.preset_version, reverse=True):
                if p.preset_version == version:
                    return p
            raise ValueError(
                f"预设 {preset_id!r} 无版本 v{version}"
                f"（可用: {sorted({p.preset_version for p in candidates})}）")
        return max(candidates, key=lambda p: p.preset_version)

    def list_available(self) -> list[CreativePreset]:
        presets = list(BUILTIN_PRESETS)
        for p in self._load_workspace_all():
            presets = [x for x in presets
                       if not (x.preset_id == p.preset_id
                               and x.preset_version == p.preset_version)]
            presets.append(p)
        return sorted(presets, key=lambda p: (p.preset_id, p.preset_version))

    # ── 写入 ──

    def save_workspace_preset(self, preset: CreativePreset) -> None:
        if preset.source != PresetSource.WORKSPACE:
            raise ValueError(
                "save_workspace_preset 只接受 source=workspace 的预设（builtin 只读）")
        if preset.schema_version != "0.2":
            raise ValueError(
                f"不支持的 schema_version: {preset.schema_version}（当前仅 0.2）")
        pdir = self._preset_dir()
        if pdir is None:
            raise ValueError(
                "PresetRegistry 未配置 workspace_dir，无法保存 workspace 预设")
        pdir.mkdir(parents=True, exist_ok=True)
        target = pdir / f"{preset.preset_id}_v{preset.preset_version}.json"
        if target.exists():
            raise ValueError(
                f"{preset.preset_id} v{preset.preset_version} 已存在"
                "——版本即快照身份，请递增 preset_version")
        write_json(str(target), preset.model_dump())

    # ── 内部 ──

    def _preset_dir(self) -> Path | None:
        if self.workspace_dir is None:
            return None
        return Path(self.workspace_dir) / "presets"

    def _load_workspace_all(self) -> list[CreativePreset]:
        pdir = self._preset_dir()
        if pdir is None or not pdir.exists():
            return []
        presets = []
        for f in sorted(pdir.glob("*.json")):
            try:
                presets.append(CreativePreset.model_validate(read_json(str(f))))
            except Exception as e:
                print(f"  ! 跳过损坏的 preset 快照 {f.name}: {e}")
        return presets
