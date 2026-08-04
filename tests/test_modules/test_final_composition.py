"""Final Composition 验收测试 — M4-06A（A-018/C-046）。

验收锚点：
  1. 章节 render 产物缺失 → compose reject；全 done → final 生成
  2. Final Artifact 注册（timeline + render_execution 版本边 → 单跳 stale）
  3. provider swap（mock ↔ 第二 composer）→ final 产物不同，上游不变
  4. Composition 不修改任何上游（script/scene/audio/timeline/render 产物）
附加: final_manifest.json 落盘 / reconcile 不虚增 / 章节序 = timeline 语义 /
      checkpoint composition / ffmpeg 真实 concat。
"""

import json
import shutil

import pytest

from src.core.artifacts import ArtifactStore
from src.modules.audio_runtime import MockProvider, run_audio
from src.modules.final_composition import (MockCompositionProvider,
                                           run_final_composition)
from src.modules.preset_registry import PresetRegistry
from src.modules.render_execution import MockRenderer, run_render_execution
from src.modules.timeline_assembly import assemble_timeline
from src.services.scene_handoff import propose_scene_from_plan
from src.services.scene_plan import apply_scene
from src.services.proposal import ProposalService


def _preset():
    return PresetRegistry().get("technical_explainer")


def _scaffold(tmp_path):
    script = {"script_id": "权限模式", "sections": [
        {"section_id": "ch_01", "title": "章节一",
         "narration": [{"id": "n_001", "text": "第一句内容。", "target_seconds": 5},
                       {"id": "n_002", "text": "第二句内容。", "target_seconds": 5}]},
        {"section_id": "ch_02", "title": "章节二",
         "narration": [{"id": "n_003", "text": "第三句内容。", "target_seconds": 5}]}]}
    plan = {"scene_plan_id": "权限模式", "chapters": [
        {"chapter_id": "ch_01", "theme": "gentleman", "steps": [
            {"step_id": "ch_01_s01", "type": "text", "title": "第一步",
             "narration_ref": "n_001"},
            {"step_id": "ch_01_s02", "type": "text", "title": "第二步",
             "narration_ref": "n_002"}]},
        {"chapter_id": "ch_02", "theme": "gentleman", "steps": [
            {"step_id": "ch_02_s01", "type": "text", "title": "第三步",
             "narration_ref": "n_003"}]}]}
    (tmp_path / "planning").mkdir(parents=True, exist_ok=True)
    (tmp_path / "planning" / "script.json").write_text(
        json.dumps(script, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "scenes").mkdir(parents=True, exist_ok=True)
    (tmp_path / "scenes" / "scene_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "config").mkdir(parents=True, exist_ok=True)
    (tmp_path / "config" / "preset.json").write_text(
        json.dumps(_preset().model_dump(), ensure_ascii=False), encoding="utf-8")
    (tmp_path / "runtime").mkdir(parents=True, exist_ok=True)
    (tmp_path / "runtime" / "checkpoint.json").write_text(
        json.dumps({"stages": {}}, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def _accept_scenes(ws):
    store = ArtifactStore(str(ws))
    plan = json.loads((ws / "scenes" / "scene_plan.json").read_text("utf-8"))
    for ch in plan["chapters"]:
        for s in ch["steps"]:
            r = propose_scene_from_plan(store, s["step_id"], preset=_preset())
            svc = ProposalService(str(store.root))
            svc.create({"proposal_id": r["proposal_id"], "type": "creation",
                        "target": {"artifact_id": "scene", "step_id": s["step_id"]},
                        "change_summary": "handoff", "impact_set": [],
                        "payload": r["payload"],
                        "decision_origin": "system_default"})
            apply_scene(store, r["payload"]["scene"], r["proposal_id"])
            svc.transition(r["proposal_id"], "accepted")
    return store


def _ws(tmp_path, rendered=True):
    """完整 workspace：scenes + audio + timeline + render_execution。"""
    ws = _scaffold(tmp_path)
    _accept_scenes(ws)
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    assemble_timeline(str(ws))
    if rendered:
        run_render_execution(str(ws), provider=MockRenderer())
    return ws


def _final_doc(ws):
    doc = ArtifactStore(str(ws)).read("final_artifact")
    assert doc is not None
    return doc["content"], doc


# ── 验收 1：gate ──────────────────────────────────────────────────────

def test_composition_requires_timeline(tmp_path):
    """无 timeline → reject（语义锚点未建立；render_execution 也依赖 timeline）。"""
    ws = _scaffold(tmp_path)
    _accept_scenes(ws)
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    with pytest.raises(ValueError, match="缺失 timeline"):
        run_final_composition(str(ws))


def test_composition_requires_render_execution(tmp_path):
    ws = _scaffold(tmp_path)
    _accept_scenes(ws)
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    assemble_timeline(str(ws))
    with pytest.raises(ValueError, match="缺失 render_execution"):
        run_final_composition(str(ws))


def test_composition_rejects_missing_chapter_artifact(tmp_path):
    """验收 1a：章节 render 产物缺失 → reject（不生成半成品 final）。"""
    ws = _ws(tmp_path)
    (ws / "renders" / "final" / "chapter_ch_02.mock").unlink()
    with pytest.raises(ValueError, match="章节渲染产物缺失"):
        run_final_composition(str(ws))
    assert not (ws / "renders" / "final" / "video.mock").exists()
    assert ArtifactStore(str(ws)).read("final_artifact") is None


# ── 全链合成 ──────────────────────────────────────────────────────────

def test_composition_full_chain_mock(tmp_path):
    """验收 1b：全 done → final 生成（mock）——manifest 落盘 + artifact 注册。"""
    ws = _ws(tmp_path)
    r = run_final_composition(str(ws))
    assert r["ok"] and r["chapters"] == ["ch_01", "ch_02"]
    assert r["duration"] == 1.8  # 1.2 + 0.6（章节 duration 和，确定性）
    out = ws / "renders" / "final" / "video.mock"
    assert out.exists() and out.stat().st_size > 0

    manifest = json.loads((ws / "renders" / "final_manifest.json")
                          .read_text("utf-8"))
    assert manifest["final_manifest_version"] == "1.0"
    assert manifest["timeline_ref"] == {"artifact": "timeline", "version": 1}
    assert [c["chapter_id"] for c in manifest["chapters"]] == ["ch_01", "ch_02"]
    assert manifest["composition"] == {"method": "concat", "transition": "none"}

    content, doc = _final_doc(ws)
    assert content["output"] == {"artifact": "renders/final/video.mock",
                                 "format": "mock"}
    assert content["duration"] == 1.8
    assert doc["generated_from"] == [
        {"artifact": "timeline", "version": 1},
        {"artifact": "render_execution", "version": 1}]

    cp = json.loads((ws / "runtime" / "checkpoint.json").read_text("utf-8"))
    assert cp["stages"]["composition"] == "done"


def test_composition_order_follows_timeline(tmp_path):
    """章节序 = timeline audio track 顺序（非任意序——语义断言）。"""
    ws = _ws(tmp_path)
    run_final_composition(str(ws))
    out = (ws / "renders" / "final" / "video.mock").read_bytes()
    assert b"ch_01,ch_02" in out  # MockCompositionProvider 记录章节序


# ── 验收 2：stale 单跳 ────────────────────────────────────────────────

def test_composition_stale_after_timeline_bump(tmp_path):
    """timeline v1→v2 → final_artifact 单跳 stale（C-036）。"""
    ws = _ws(tmp_path)
    run_final_composition(str(ws))
    store = ArtifactStore(str(ws))
    assert store.is_stale("final_artifact") is False

    script = json.loads((ws / "planning" / "script.json").read_text("utf-8"))
    script["sections"][0]["narration"][0]["text"] = "第一句内容变得很长很长。"
    (ws / "planning" / "script.json").write_text(
        json.dumps(script, ensure_ascii=False), encoding="utf-8")
    for ch in ("ch_01", "ch_02"):
        (ws / "audio" / "artifacts" / f"chapter_{ch}.mp3").unlink()
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    assemble_timeline(str(ws))
    assert store.current_version("timeline") == 2
    assert store.is_stale("final_artifact") is True  # 单跳 stale
    assert store.is_stale("render_execution") is True  # 同层也 stale


def test_composition_stale_after_render_execution_bump(tmp_path):
    """render_execution v1→v2 → final_artifact stale。"""
    ws = _ws(tmp_path)
    run_final_composition(str(ws))
    store = ArtifactStore(str(ws))
    # 第二 provider 重渲染 → render_execution 内容变化 → v2
    class _OtherRenderer(MockRenderer):
        def render(self, job, workspace_dir, chapter_id, timeline, output_path):
            from pathlib import Path
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            Path(output_path).write_bytes(f"other:{chapter_id}".encode("utf-8"))
            return {"artifact": str(Path(output_path).relative_to(workspace_dir)),
                    "duration": 1.0}
    # 删除既有产物 → 重渲染（否则 checkpoint done + 文件存在 → skip）
    for ch in ("ch_01", "ch_02"):
        (ws / "renders" / "final" / f"chapter_{ch}.mock").unlink()
    run_render_execution(str(ws), provider=_OtherRenderer())
    assert store.current_version("render_execution") == 2
    assert store.is_stale("final_artifact") is True


# ── 验收 3：provider swap ─────────────────────────────────────────────

class _OtherComposer(MockCompositionProvider):
    """同接口第二 composer：产物字节不同。"""

    def compose(self, final_manifest, workspace_dir, output_path):
        from pathlib import Path
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(
            f"other-compose:{len(final_manifest['chapters'])}".encode("utf-8"))
        return {"artifact": str(Path(output_path).relative_to(workspace_dir))}


def test_composition_provider_swap_changes_only_final(tmp_path):
    """验收 3：同一输入换 composer → 只改变 final media；上游全部不变。"""
    ws1 = _ws(tmp_path / "a")
    ws2 = _ws(tmp_path / "b")
    before1 = (ws1 / "planning" / "script.json").read_bytes()
    before2 = (ws2 / "planning" / "script.json").read_bytes()
    render1 = (ws1 / "renders" / "final" / "chapter_ch_01.mock").read_bytes()
    render2 = (ws2 / "renders" / "final" / "chapter_ch_01.mock").read_bytes()

    run_final_composition(str(ws1), provider=MockCompositionProvider())
    run_final_composition(str(ws2), provider=_OtherComposer())

    f1 = (ws1 / "renders" / "final" / "video.mock").read_bytes()
    f2 = (ws2 / "renders" / "final" / "video.mock").read_bytes()
    assert f1 != f2  # final 产物不同

    store1, store2 = ArtifactStore(str(ws1)), ArtifactStore(str(ws2))
    # 上游均不变（script/scene/audio/timeline/render）
    assert before1 == before2 == (ws2 / "planning" / "script.json").read_bytes()
    assert render1 == render2
    for sid in ("ch_01_s01", "ch_01_s02", "ch_02_s01"):
        assert store1.current_version(f"scene_{sid}") == 1
    assert store1.current_version("audio_manifest") == 1
    assert store1.current_version("timeline") == 1
    assert store1.current_version("render_execution") == 1


# ── 验收 4：Composition 不修改上游 ────────────────────────────────────

def test_composition_does_not_mutate_upstream(tmp_path):
    """验收 4：组合后 script/scene/audio/timeline/render 产物字节不变。"""
    ws = _ws(tmp_path)
    script_before = (ws / "planning" / "script.json").read_bytes()
    render_before = {
        ch: (ws / "renders" / "final" / f"chapter_{ch}.mock").read_bytes()
        for ch in ("ch_01", "ch_02")}
    boundary_before = (ws / "audio" / "boundaries"
                       / "chapter_ch_01.boundaries.json").read_bytes()

    run_final_composition(str(ws))

    assert (ws / "planning" / "script.json").read_bytes() == script_before
    for ch, b in render_before.items():
        assert (ws / "renders" / "final" / f"chapter_{ch}.mock").read_bytes() == b
    assert (ws / "audio" / "boundaries"
            / "chapter_ch_01.boundaries.json").read_bytes() == boundary_before
    store = ArtifactStore(str(ws))
    for sid in ("ch_01_s01", "ch_01_s02", "ch_02_s01"):
        assert store.current_version(f"scene_{sid}") == 1
    assert store.current_version("audio_manifest") == 1
    assert store.current_version("timeline") == 1
    assert store.current_version("render_execution") == 1


# ── reconcile ─────────────────────────────────────────────────────────

def test_composition_rerun_no_version_inflation(tmp_path):
    """内容不变重跑 → final_artifact 版本不虚增（防假 stale）。"""
    ws = _ws(tmp_path)
    run_final_composition(str(ws))
    store = ArtifactStore(str(ws))
    assert store.current_version("final_artifact") == 1
    r = run_final_composition(str(ws))
    assert r["status"] == "skipped"
    assert store.current_version("final_artifact") == 1
    assert store.is_stale("final_artifact") is False


# ── ffmpeg 真实 concat（环境就绪时）───────────────────────────────────

@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg 未安装")
def test_composition_ffmpeg_concat_real_mp4(tmp_path):
    """ffmpeg_concat：真实 video.mp4（章节 mp4 流拷贝拼接）。"""
    import subprocess
    ws = _scaffold(tmp_path)
    _accept_scenes(ws)
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    assemble_timeline(str(ws))
    # 真实音频（sine mp3）→ FFmpegRenderer 章节 mp4 → concat
    for ch_id, dur in (("ch_01", 1.2), ("ch_02", 0.6)):
        p = ws / "audio" / "artifacts" / f"chapter_{ch_id}.mp3"
        proc = subprocess.run(
            [shutil.which("ffmpeg"), "-y", "-f", "lavfi", "-i",
             f"sine=frequency=440:duration={dur}", str(p)],
            capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr[-300:]
    run_render_execution(str(ws), provider="ffmpeg")
    r = run_final_composition(str(ws), provider="ffmpeg_concat")
    assert r["status"] in ("written", "skipped")
    v = ws / "renders" / "final" / "video.mp4"
    assert v.exists() and v.stat().st_size > 0
    content, _ = _final_doc(ws)
    assert content["output"] == {"artifact": "renders/final/video.mp4",
                                 "format": "mp4"}
    assert content["duration"] == 1.8


# ── workspace 集成 ────────────────────────────────────────────────────

def test_workspace_run_final_composition(monkeypatch, tmp_path):
    """workspace：create → audio → timeline → render-execute → compose 全链。"""
    from src.modules.script_pipeline import ScriptWorkspace
    split = json.dumps({"title": "t", "chapters": [{"id": "ch_01", "title": "c",
        "nodes": [{"id": "n_001", "chapter_id": "ch_01", "purpose": "p",
                   "narration_text": "x。", "duration_sec": 8}]}]},
        ensure_ascii=False)
    hook = json.dumps({"hooks": [{"node_id": "n_001", "hook": "h", "payoff": "p"}]},
                      ensure_ascii=False)
    shot = json.dumps({"shots": []}, ensure_ascii=False)

    class Rec:
        def __init__(self):
            self.prompts = []

        def chat(self, *, messages, system, max_tokens):
            self.prompts.append(messages[0]["content"])
            return [split, hook, shot].pop(0) if self.prompts else split

    monkeypatch.setattr("src.modules.axis_planner.planner.create_planning_provider",
                        lambda: Rec())
    src = tmp_path / "in.md"
    src.write_text("# 权限模式\n\n六种模式。", encoding="utf-8")
    ws = ScriptWorkspace(str(tmp_path))
    ws.create(str(src))
    ws.run_audio(provider=MockProvider())
    _accept_scenes(tmp_path)
    ws.run_timeline()
    ws.run_render_execution()
    r = ws.run_final_composition()
    assert r["ok"] and r["chapters"] == ["ch_01"]
    assert (tmp_path / "renders" / "final" / "video.mock").exists()
    assert (tmp_path / "renders" / "final_manifest.json").exists()
    content, doc = _final_doc(tmp_path)
    assert doc["generated_from"][0]["artifact"] == "timeline"
    assert doc["generated_from"][1] == {"artifact": "render_execution",
                                        "version": 1}
    assert content["duration"] == 0.2  # "x。" 2 字 × 0.1
