"""ScriptWorkspace 生命周期测试 — A-011。

create（脚手架 + 意图落盘 + checkpoint）/ resume（消费 config 不重解析、
跳过已完成阶段、部分失败后继续）/ 解析单次约束。
"""

import json
from pathlib import Path

import pytest

from src.models.creative_preset import CreativePreset
from src.modules.audio_runtime import MockProvider
from src.modules.script_pipeline import PIPELINE_VERSION, ScriptWorkspace
from src.modules.preset_registry import PresetRegistry


class RecordingProvider:
    def __init__(self, responses):
        self.responses = list(responses)
        self.prompts = []

    def chat(self, *, messages, system, max_tokens):
        self.prompts.append(messages[0]["content"])
        return self.responses.pop(0)


_SPLIT = json.dumps({
    "title": "测试", "chapters": [{"id": "ch_01", "title": "章节一", "nodes": [
        {"id": "n_001", "chapter_id": "ch_01", "purpose": "权限模式概述",
         "narration_text": "六种模式控制 Agent 访问。", "duration_sec": 8}]}]},
    ensure_ascii=False)
_HOOK = json.dumps({"hooks": [{"node_id": "n_001", "hook": "你知道有几种吗？",
                               "payoff": "六种。", "hook_resolved_at": "n_002"}]},
                   ensure_ascii=False)
_SHOT = json.dumps({"shots": []}, ensure_ascii=False)


def _patch_provider(monkeypatch):
    rec = RecordingProvider([_SPLIT, _HOOK, _SHOT])
    monkeypatch.setattr("src.modules.axis_planner.planner.create_planning_provider",
                        lambda: rec)
    return rec


def _src(tmp_path, name="in.md") -> str:
    p = tmp_path / name
    p.write_text("# 权限模式\n\n六种模式控制 Agent 访问。", encoding="utf-8")
    return str(p)


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_create_scaffolds_and_runs(monkeypatch, tmp_path):
    _patch_provider(monkeypatch)
    ws_dir = tmp_path / "ws"
    result = ScriptWorkspace(str(ws_dir)).create(_src(tmp_path))

    assert (ws_dir / "config" / "preset.json").exists()
    assert (ws_dir / "runtime" / "generation_context.json").exists()
    assert (ws_dir / "runtime" / "checkpoint.json").exists()
    assert result.stages == {"normalize": "done", "plan_axes": "done",
                             "compile_storyboard": "done"}
    for v in result.artifacts.values():
        assert Path(v).exists(), v
    cp = _read(ws_dir / "runtime" / "checkpoint.json")
    assert cp["pipeline_version"] == PIPELINE_VERSION


def test_create_records_intent_facts(monkeypatch, tmp_path):
    _patch_provider(monkeypatch)
    ws_dir = tmp_path / "ws"
    ScriptWorkspace(str(ws_dir)).create(_src(tmp_path),
                                        preset_ref="documentary_story@1")

    preset = CreativePreset.model_validate(_read(ws_dir / "config" / "preset.json"))
    assert preset.preset_id == "documentary_story" and preset.preset_version == 1

    gc = _read(ws_dir / "runtime" / "generation_context.json")
    assert gc["pipeline_version"] == PIPELINE_VERSION
    assert gc["input_source"] == "in.md"
    assert gc["preset"] == {"id": "documentary_story", "version": 1}
    assert gc["preset_source"] == "builtin"
    assert gc["default_preset"] is False


def test_create_existing_workspace_raises(monkeypatch, tmp_path):
    _patch_provider(monkeypatch)
    ws_dir = tmp_path / "ws"
    ScriptWorkspace(str(ws_dir)).create(_src(tmp_path))
    with pytest.raises(ValueError, match="用 resume 恢复"):
        ScriptWorkspace(str(ws_dir)).create(_src(tmp_path))


def test_resume_skips_completed_stages(monkeypatch, tmp_path):
    rec = _patch_provider(monkeypatch)
    ws_dir = tmp_path / "ws"
    ScriptWorkspace(str(ws_dir)).create(_src(tmp_path))

    result = ScriptWorkspace(str(ws_dir)).resume()
    assert result.resumed is True
    assert result.stages == {"normalize": "skipped", "plan_axes": "skipped",
                             "compile_storyboard": "skipped"}
    assert len(rec.prompts) == 3  # resume 不触发任何 LLM 调用


def test_resume_reuses_preset_from_config(monkeypatch, tmp_path):
    _patch_provider(monkeypatch)
    ws_dir = tmp_path / "ws"
    ScriptWorkspace(str(ws_dir)).create(_src(tmp_path),
                                        preset_ref="casual_creator@1")

    result = ScriptWorkspace(str(ws_dir)).resume()
    assert result.preset.preset_id == "casual_creator"  # 消费 config，不重解析
    assert result.generation_context["preset"] == {"id": "casual_creator", "version": 1}


def test_resume_after_partial_failure(monkeypatch, tmp_path):
    """compile 失败 → checkpoint 停在 plan_axes；resume 只补 compile。"""
    rec = _patch_provider(monkeypatch)
    ws_dir = tmp_path / "ws"
    from src.modules.storyboard_compiler.compiler import compile_project as real
    calls = {"n": 0}

    def flaky(*a, **kw):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("模拟 compile 失败")
        return real(*a, **kw)

    # 打在 runner 命名空间：runner 已把 compile_project import 进自己模块
    monkeypatch.setattr("src.modules.script_pipeline.runner.compile_project", flaky)
    with pytest.raises(RuntimeError, match="模拟 compile 失败"):
        ScriptWorkspace(str(ws_dir)).create(_src(tmp_path))

    cp = _read(ws_dir / "runtime" / "checkpoint.json")["stages"]
    assert cp == {"normalize": "done", "plan_axes": "done"}  # compile 未标记

    result = ScriptWorkspace(str(ws_dir)).resume()
    assert result.stages == {"normalize": "skipped", "plan_axes": "skipped",
                             "compile_storyboard": "done"}
    assert len(rec.prompts) == 3  # plan_axes 未重跑（checkpoint 生效）
    assert (ws_dir / "scenes" / "scene_plan.json").exists()


def test_resume_without_checkpoint_raises(tmp_path):
    with pytest.raises(ValueError, match="无 checkpoint"):
        ScriptWorkspace(str(tmp_path / "ws")).resume()


def test_create_invalid_preset_rejected(monkeypatch, tmp_path):
    _patch_provider(monkeypatch)
    ws_dir = tmp_path / "ws"
    with pytest.raises(ValueError, match="未知预设"):
        ScriptWorkspace(str(ws_dir)).create(_src(tmp_path), preset_ref="xxx@9")
    assert not (ws_dir / "config" / "preset.json").exists()  # 不落意图事实


# ── M4-01 Render Manifest Runtime（C-041）──

def _patch_enrich(monkeypatch):
    rec = RecordingProvider([
        json.dumps([{"step_id": "ch_01_s01", "device": "statement",
                     "data": {"headline": "六种模式"}}], ensure_ascii=False)])
    monkeypatch.setattr("src.modules.content_enricher.enricher.create_batch_provider",
                        lambda: rec)
    return rec


def _seed_vendor(tmp_path):
    from src.utils.vendor import VENDOR_FILES, vendor_dir
    vd = vendor_dir(str(tmp_path))
    vd.mkdir(parents=True, exist_ok=True)
    for name in VENDOR_FILES:
        (vd / name).write_bytes(b"x" * 2000)


def test_run_render_orchestrates_chain(monkeypatch, tmp_path):
    """M4-01：create → run_render → manifest + renders/<ch>/index.html + 消费证据。"""
    _patch_provider(monkeypatch)
    _patch_enrich(monkeypatch)
    _seed_vendor(tmp_path)

    ws = ScriptWorkspace(str(tmp_path))
    ws.create(_src(tmp_path))
    result = ws.run_render(review=False, mode="preview")

    assert (tmp_path / "renders" / "manifest.json").exists()
    assert (tmp_path / "renders" / "ch_01" / "index.html").exists()
    assert result.chapters == ["ch_01"]
    assert result.validation_findings == []
    assert result.stages == {"enrich_content": "done",
                             "render_manifest": "done",
                             "chapter_render": "done"}
    # 编排链 1/3 落地：enriched 产物存在
    assert (tmp_path / "scenes" / "enriched_scenes.json").exists()
    # manifest 溯源：preset 从 config 意图事实读取（不重新解析）
    data = _read(tmp_path / "renders" / "manifest.json")
    assert data["source_context"] == {"preset_id": "technical_explainer",
                                      "preset_version": 1}
    # renderer 消费证据（render_meta）
    meta = _read(tmp_path / "renders" / "ch_01" / "render_meta.json")
    assert meta["theme"] == "gentleman"
    assert meta["visual_direction"]["typography"] == "mono"
    assert meta["render_defaults"]["transition_style"] == "fade"


def test_run_render_documentary_preset_consumed(monkeypatch, tmp_path):
    """documentary_story → manifest 溯源 + serif 落入 HTML（决策影响产物）。"""
    _patch_provider(monkeypatch)
    _patch_enrich(monkeypatch)
    _seed_vendor(tmp_path)

    ws = ScriptWorkspace(str(tmp_path))
    ws.create(_src(tmp_path), preset_ref="documentary_story@1")
    ws.run_render(review=False, mode="preview")

    data = _read(tmp_path / "renders" / "manifest.json")
    assert data["source_context"] == {"preset_id": "documentary_story",
                                      "preset_version": 1}
    vd = data["chapters"][0]["scene_refs"][0]["visual_direction"]
    assert vd["layout"] == "fullscreen" and vd["typography"] == "serif"
    html = (tmp_path / "renders" / "ch_01" / "index.html").read_text("utf-8")
    assert "Georgia" in html
    assert "radial-gradient(ellipse 55% 40% at 18% 28%" in html  # abstract 注入


def test_run_render_requires_checkpoint(tmp_path):
    with pytest.raises(ValueError, match="无 checkpoint"):
        ScriptWorkspace(str(tmp_path)).run_render()


def test_run_render_requires_scene_plan(monkeypatch, tmp_path):
    """有 checkpoint 但剧本段未产出 → 明确报错（不能渲染空计划）。"""
    _patch_provider(monkeypatch)
    ws = ScriptWorkspace(str(tmp_path))
    ws.create(_src(tmp_path))
    (tmp_path / "scenes" / "scene_plan.json").unlink()
    with pytest.raises(ValueError, match="scene_plan.json 缺失"):
        ws.run_render()


# ── M4-02 Manifest Gate（C-042）：confirmed 模式 ─────────────────────────

def _accept_all_plan_steps(ws_dir):
    """对 scene_plan 全部 step 走 propose（system_default）→ accept 链。"""
    """对 scene_plan 全部 step 走 propose（system_default）→ accept 链。"""
    from src.core.artifacts import ArtifactStore
    from src.services.proposal import ProposalService
    from src.services.scene_handoff import propose_scene_from_plan
    from src.services.scene_plan import apply_scene
    import json as _json
    plan = _json.loads((ws_dir / "scenes" / "scene_plan.json").read_text("utf-8"))
    store = ArtifactStore(str(ws_dir))
    for ch in plan["chapters"]:
        for s in ch["steps"]:
            sid = s["step_id"]
            r = propose_scene_from_plan(store, sid)
            svc = ProposalService(str(ws_dir))
            svc.create({"proposal_id": r["proposal_id"], "type": "creation",
                        "target": {"artifact_id": "scene", "step_id": sid},
                        "change_summary": "handoff", "impact_set": [],
                        "payload": r["payload"], "decision_origin": "system_default"})
            apply_scene(store, r["payload"]["scene"], r["proposal_id"])
            svc.transition(r["proposal_id"], "accepted")


def test_run_render_confirmed_rejects_unconfirmed(monkeypatch, tmp_path):
    """验收 1：未 accept scene → confirmed 模式明确报错（Render Manifest Input Rule）。"""
    _patch_provider(monkeypatch)
    _patch_enrich(monkeypatch)
    _seed_vendor(tmp_path)
    ws = ScriptWorkspace(str(tmp_path))
    ws.create(_src(tmp_path))
    with pytest.raises(ValueError, match="未确认的 scene"):
        ws.run_render(review=False, mode="confirmed")
    assert not (tmp_path / "renders" / "manifest.json").exists()  # 不产半成品


def test_run_render_confirmed_full_chain(monkeypatch, tmp_path):
    """验收 2：accept 全部 step → audio → timeline → confirmed 渲染成功
    + render_manifest 资产锚点。"""
    _patch_provider(monkeypatch)
    _patch_enrich(monkeypatch)
    _seed_vendor(tmp_path)
    ws = ScriptWorkspace(str(tmp_path))
    ws.create(_src(tmp_path))
    _accept_all_plan_steps(tmp_path)
    ws.run_audio(provider=MockProvider())
    ws.run_timeline()

    result = ws.run_render(review=False, mode="confirmed")
    assert result.chapters == ["ch_01"]
    data = _read(tmp_path / "renders" / "manifest.json")
    ref = data["chapters"][0]["scene_refs"][0]
    assert ref["scene_type"] in {"statement", "flow"}  # 从 confirmed 资产取
    assert ref["scene_artifact_version"] == 1
    from src.core.artifacts import ArtifactStore
    doc = ArtifactStore(str(tmp_path)).read("render_manifest")
    assert doc is not None and doc["version"] == 1
    assert doc["generated_from"][-1] == {"artifact": "timeline", "version": 1}
    assert (tmp_path / "renders" / "ch_01" / "index.html").exists()


def test_run_render_confirmed_rejects_missing_timeline(monkeypatch, tmp_path):
    """M4-04 验收 5：scene + audio 齐备但未组装 timeline → confirmed reject。"""
    _patch_provider(monkeypatch)
    _patch_enrich(monkeypatch)
    _seed_vendor(tmp_path)
    ws = ScriptWorkspace(str(tmp_path))
    ws.create(_src(tmp_path))
    _accept_all_plan_steps(tmp_path)
    ws.run_audio(provider=MockProvider())
    with pytest.raises(ValueError, match="缺失 timeline"):
        ws.run_render(review=False, mode="confirmed")
    assert not (tmp_path / "renders" / "manifest.json").exists()


def test_run_render_confirmed_stale_after_revision(monkeypatch, tmp_path):
    """验收 3：scene 修订 v2 → render_manifest 单跳 stale（复用 C-036）。"""
    _patch_provider(monkeypatch)
    _patch_enrich(monkeypatch)
    _seed_vendor(tmp_path)
    ws = ScriptWorkspace(str(tmp_path))
    ws.create(_src(tmp_path))
    _accept_all_plan_steps(tmp_path)
    ws.run_audio(provider=MockProvider())
    ws.run_timeline()
    ws.run_render(review=False, mode="confirmed")

    from src.core.artifacts import ArtifactStore
    from src.services.scene_revision import apply_scene_revision
    store = ArtifactStore(str(tmp_path))
    apply_scene_revision(store, "ch_01_s01", "body",
                         json.dumps([{"kind": "text", "content": "修订"}],
                                    ensure_ascii=False))
    assert store.is_stale("render_manifest") is True


def test_run_render_unknown_mode_rejected(monkeypatch, tmp_path):
    _patch_provider(monkeypatch)
    ws = ScriptWorkspace(str(tmp_path))
    ws.create(_src(tmp_path))
    with pytest.raises(ValueError, match="未知渲染模式"):
        ws.run_render(mode="hologram")
