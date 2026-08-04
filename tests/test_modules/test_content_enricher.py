"""content_enricher 预设消费测试（A-010 Phase 2.3）。

visual_direction(color_system + illustration_style + typography)
→ 每章 prompt 的"视觉方向"块。
"""

import json

from src.modules.content_enricher.enricher import (_build_chapter_prompt,
                                                   enrich_scenes)
from src.modules.preset_registry import PresetRegistry


class RecordingProvider:
    def __init__(self, responses):
        self.responses = list(responses)
        self.prompts = []

    def chat(self, *, messages, system, max_tokens):
        self.prompts.append(messages[0]["content"])
        return self.responses.pop(0)


def _ctx(**kw) -> dict:
    data = {
        "chapter_id": "ch_01", "title": "章", "step_ids": ["ch_01_s01"],
        "steps": [{"step_id": "ch_01_s01", "title": "t", "type": "text",
                   "narration": "n", "extra": ""}],
        "pool_str": "(none)", "source_excerpt": "src",
    }
    data.update(kw)
    return data


def test_chapter_prompt_includes_direction_block():
    ctx = _ctx(visual_direction="## 视觉方向（用户预设）\n\n- 配色系统: 深色（深底、浅色文字）")
    prompt = _build_chapter_prompt(ctx)
    assert "视觉方向" in prompt and "深色（深底、浅色文字）" in prompt


def test_chapter_prompt_without_direction_unchanged():
    prompt = _build_chapter_prompt(_ctx())
    assert "视觉方向" not in prompt
    assert "Info Pool" in prompt


def _run_script_stage(monkeypatch, tmp_path):
    from src.modules.script_pipeline import ScriptPipelineRunner
    split = json.dumps({"title": "t", "chapters": [{"id": "ch_01", "title": "c",
        "nodes": [{"id": "n_001", "chapter_id": "ch_01", "purpose": "p",
                   "narration_text": "x", "duration_sec": 8}]}]}, ensure_ascii=False)
    hook = json.dumps({"hooks": [{"node_id": "n_001", "hook": "h", "payoff": "p"}]},
                      ensure_ascii=False)
    shot = json.dumps({"shots": []}, ensure_ascii=False)
    monkeypatch.setattr("src.modules.axis_planner.planner.create_planning_provider",
                        lambda: RecordingProvider([split, hook, shot]))
    src = tmp_path / "in.md"
    src.write_text("# 主题\n\n正文。", encoding="utf-8")
    ScriptPipelineRunner(str(tmp_path)).run(str(src))


def test_enrich_prompt_receives_preset_direction(monkeypatch, tmp_path):
    """全链：剧本段产物 → enrich 消费 preset（documentary: dark/serif/abstract）。"""
    _run_script_stage(monkeypatch, tmp_path)
    preset = PresetRegistry().get("documentary_story")

    enrich_provider = RecordingProvider([
        json.dumps([{"step_id": "ch_01_s01", "device": "statement",
                     "data": {"headline": "h"}}], ensure_ascii=False)])
    enrich_scenes(str(tmp_path / "scenes" / "scene_plan.json"),
                  str(tmp_path), provider=enrich_provider, review=False,
                  preset=preset.model_dump())

    prompt = enrich_provider.prompts[0]
    assert "视觉方向" in prompt
    assert "深色（深底、浅色文字）" in prompt  # color_system=dark
    assert "衬线（书卷感）" in prompt          # typography=serif
    assert "抽象图形/大留白" in prompt          # illustration_style=abstract


def test_enrich_without_preset_has_no_direction(monkeypatch, tmp_path):
    _run_script_stage(monkeypatch, tmp_path)
    enrich_provider = RecordingProvider([
        json.dumps([{"step_id": "ch_01_s01", "device": "statement",
                     "data": {"headline": "h"}}], ensure_ascii=False)])
    enrich_scenes(str(tmp_path / "scenes" / "scene_plan.json"),
                  str(tmp_path), provider=enrich_provider, review=False)
    assert "视觉方向" not in enrich_provider.prompts[0]
