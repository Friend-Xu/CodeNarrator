"""Render Execution 验收测试 — M4-05（A-017/C-045）。

验收锚点：
  1. 无 timeline → run_render_execution reject
  2. provider swap（mock ↔ 第二 provider）→ render artifact 不同，
     上游 script/scene/audio/timeline 均不变
  3. ch3 渲染失败 → resume 只重试 ch3（ch1/2 skip）
附加: render_execution artifact 注册（timeline 版本边）/ reconcile 不虚增 /
      job 版本校验 / ffmpeg 真实渲染（环境就绪时）。
"""

import json
import shutil

import pytest

from src.core.artifacts import ArtifactStore
from src.modules.audio_runtime import MockProvider, run_audio
from src.modules.preset_registry import PresetRegistry
from src.modules.render_execution import (FFmpegRenderer, MockRenderer,
                                          run_render_execution)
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


def _ws(tmp_path, with_timeline=True):
    """完整 workspace：script + scene_plan + confirmed scenes + audio + timeline。"""
    ws = _scaffold(tmp_path)
    _accept_scenes(ws)
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    if with_timeline:
        assemble_timeline(str(ws))
    return ws


def _exec_doc(ws):
    doc = ArtifactStore(str(ws)).read("render_execution")
    assert doc is not None
    return doc["content"], doc


# ── 验收 1：Timeline gate ─────────────────────────────────────────────

def test_execution_requires_timeline(tmp_path):
    """验收 1：无 timeline → reject（时间事实层未建立）。"""
    ws = _ws(tmp_path, with_timeline=False)
    with pytest.raises(ValueError, match="缺失 timeline"):
        run_render_execution(str(ws))
    assert ArtifactStore(str(ws)).read("render_execution") is None


def test_execution_job_version_mismatch_rejected(tmp_path):
    """job 引用过期 timeline 版本 → reject（C-036 RC-2 延续）。"""
    from src.models.render_job import (RenderJob, RenderJobOutput,
                                       RendererRef, TimelineRef)
    ws = _ws(tmp_path)
    job = RenderJob(
        timeline_ref=TimelineRef(artifact="timeline", version=99),
        output=RenderJobOutput(format="mock"),
        renderer=RendererRef(provider="mock"))
    with pytest.raises(ValueError, match="过期"):
        run_render_execution(str(ws), job=job)


# ── 全链执行 ──────────────────────────────────────────────────────────

def test_execution_full_chain_mock(tmp_path):
    """mock provider：per-chapter 产物 + render_execution artifact 注册。"""
    ws = _ws(tmp_path)
    r = run_render_execution(str(ws))
    assert r["ok"] and r["chapters"] == ["ch_01", "ch_02"]
    assert r["failed"] == []
    for ch in ("ch_01", "ch_02"):
        p = ws / "renders" / "final" / f"chapter_{ch}.mock"
        assert p.exists() and p.stat().st_size > 0

    content, doc = _exec_doc(ws)
    assert content["renderer"]["provider"] == "mock"
    assert content["timeline_ref"] == {"artifact": "timeline", "version": 1}
    assert content["output"] == {"format": "mock", "resolution": "1920x1080"}
    ch = content["chapters"][0]
    assert ch["chapter_id"] == "ch_01"
    assert ch["artifact"] == "renders/final/chapter_ch_01.mock"
    assert ch["duration"] == 1.2 and ch["status"] == "done"
    assert doc["generated_from"] == [{"artifact": "timeline", "version": 1}]

    cp = json.loads((ws / "runtime" / "checkpoint.json").read_text("utf-8"))
    assert cp["stages"]["render_execution"] == {"ch_01": "done", "ch_02": "done"}


# ── 验收 2：Provider swap ─────────────────────────────────────────────

class _OtherRenderer(MockRenderer):
    """同接口第二 provider：产物字节不同（模拟后续媒体 renderer）。"""

    def render(self, job, workspace_dir, chapter_id, timeline, output_path):
        from pathlib import Path
        audio_item = next(
            i for t in timeline["tracks"] if t["type"] == "audio"
            for i in t["items"] if f"chapter_{chapter_id}" in i["ref"])
        duration = round(audio_item["end"] - audio_item["start"], 3)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(
            f"other-render:{chapter_id}:{duration}".encode("utf-8"))
        return {"artifact": str(Path(output_path).relative_to(workspace_dir)),
                "duration": duration}


def test_execution_provider_swap_changes_only_render_artifact(tmp_path):
    """验收 2：同一输入换 provider → 只改变 render artifact；上游四产物不变。"""
    ws1 = _ws(tmp_path / "a")
    ws2 = _ws(tmp_path / "b")
    before1 = (ws1 / "planning" / "script.json").read_bytes()
    before2 = (ws2 / "planning" / "script.json").read_bytes()

    r1 = run_render_execution(str(ws1), provider=MockRenderer())
    r2 = run_render_execution(str(ws2), provider=_OtherRenderer())
    assert r1["renderer"] == "custom" and r2["renderer"] == "custom"

    f1 = (ws1 / "renders" / "final" / "chapter_ch_01.mock").read_bytes()
    f2 = (ws2 / "renders" / "final" / "chapter_ch_01.mock").read_bytes()
    assert f1 != f2  # 产物不同

    store1, store2 = ArtifactStore(str(ws1)), ArtifactStore(str(ws2))
    # 上游均不变（script/scene/audio/timeline）
    assert before1 == before2 == (ws2 / "planning" / "script.json").read_bytes()
    for sid in ("ch_01_s01", "ch_01_s02", "ch_02_s01"):
        assert store1.current_version(f"scene_{sid}") == 1
        assert store2.current_version(f"scene_{sid}") == 1
    assert store1.current_version("audio_manifest") == 1
    assert store1.current_version("timeline") == 1
    assert store2.current_version("audio_manifest") == 1
    assert store2.current_version("timeline") == 1
    # render_execution 内容含 provider 标识 → 可追溯（timeline v1 + renderer = artifact）
    c1, _ = _exec_doc(ws1)
    c2, _ = _exec_doc(ws2)
    assert c1["chapters"] == c2["chapters"]  # 产物形状一致
    assert c1["renderer"] == c2["renderer"]  # 同 id → 内容一致（字节差异在文件）


def test_execution_stale_after_timeline_version_bump(tmp_path):
    """timeline v1→v2（内容变化）→ render_execution 单跳 stale（C-036）。"""
    ws = _ws(tmp_path)
    run_render_execution(str(ws))
    store = ArtifactStore(str(ws))
    assert store.is_stale("render_execution") is False

    # 加长 narration → 删 audio 产物 → 重生成（时长变化）→ timeline 内容变化 v2
    script = json.loads((ws / "planning" / "script.json").read_text("utf-8"))
    script["sections"][0]["narration"][0]["text"] = "第一句内容变得很长很长。"
    (ws / "planning" / "script.json").write_text(
        json.dumps(script, ensure_ascii=False), encoding="utf-8")
    for ch in ("ch_01", "ch_02"):
        (ws / "audio" / "artifacts" / f"chapter_{ch}.mp3").unlink()
    run_audio(str(ws), provider=MockProvider(), preset=_preset())
    assemble_timeline(str(ws))
    assert store.current_version("timeline") == 2
    assert store.is_stale("render_execution") is True  # 单跳 stale


# ── 验收 3：Resume ────────────────────────────────────────────────────

class _FlakyRenderer(MockRenderer):
    """指定章节抛渲染失败（模拟媒体服务故障）。"""

    def __init__(self, fail_on=("ch_02",)):
        self.fail_on = set(fail_on)
        self.calls = []

    def render(self, job, workspace_dir, chapter_id, timeline, output_path):
        self.calls.append(chapter_id)
        if chapter_id in self.fail_on:
            raise RuntimeError("模拟渲染失败")
        return super().render(job, workspace_dir, chapter_id, timeline,
                              output_path)


def test_execution_failure_records_failed(tmp_path):
    """ch2 渲染失败 → failed 记录，ch1 产物落盘，不中断整批。"""
    ws = _ws(tmp_path)
    r = run_render_execution(str(ws), provider=_FlakyRenderer(fail_on=("ch_02",)))
    assert r["failed"] == ["ch_02"]
    assert r["chapters"] == ["ch_01"]
    cp = json.loads((ws / "runtime" / "checkpoint.json").read_text("utf-8"))
    assert cp["stages"]["render_execution"] == {"ch_01": "done",
                                                "ch_02": "failed"}


def test_execution_resume_retries_only_failed(tmp_path):
    """验收 3：ch2 failed → resume 只重试 ch2（ch1 skip，不重新渲染）。"""
    ws = _ws(tmp_path)
    bad = _FlakyRenderer(fail_on=("ch_02",))
    run_render_execution(str(ws), provider=bad)
    bad_calls = len(bad.calls)

    good = MockRenderer()
    r = run_render_execution(str(ws), provider=good)
    assert r["skipped"] == ["ch_01"]  # done 章节跳过
    assert r["failed"] == []
    assert r["chapters"] == ["ch_01", "ch_02"]  # 累积：1 skip + 1 新渲染
    assert len(bad.calls) == bad_calls  # 失败 provider 未被再次调用

    r2 = run_render_execution(str(ws), provider=MockRenderer())
    assert r2["skipped"] == ["ch_01", "ch_02"]
    assert r2["chapters"] == ["ch_01", "ch_02"]


def test_execution_rerun_no_version_inflation(tmp_path):
    """全 skip 重跑 → render_execution 版本不虚增（防假 stale）。"""
    ws = _ws(tmp_path)
    run_render_execution(str(ws))
    store = ArtifactStore(str(ws))
    assert store.current_version("render_execution") == 1
    r = run_render_execution(str(ws))
    assert r["status"] == "skipped"
    assert store.current_version("render_execution") == 1
    assert store.is_stale("render_execution") is False


# ── ffmpeg 真实渲染（环境就绪时）──────────────────────────────────────

@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg 未安装")
def test_execution_ffmpeg_real_mp4(tmp_path):
    """ffmpeg provider：真实 mp4 产物（color 底 + 章节音频）。

    MockProvider 的假字节不是可解码音频——先用 ffmpeg 生成真实 sine
    mp3 替换（验收 2 的真实侧），再走 FFmpegRenderer。
    """
    import subprocess
    ws = _ws(tmp_path)
    for ch_id, dur in (("ch_01", 1.2), ("ch_02", 0.6)):
        p = ws / "audio" / "artifacts" / f"chapter_{ch_id}.mp3"
        proc = subprocess.run(
            [shutil.which("ffmpeg"), "-y", "-f", "lavfi", "-i",
             f"sine=frequency=440:duration={dur}", str(p)],
            capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr[-300:]

    r = run_render_execution(str(ws), provider="ffmpeg")
    assert r["renderer"] == "ffmpeg" and r["failed"] == []
    p = ws / "renders" / "final" / "chapter_ch_01.mp4"
    assert p.exists() and p.stat().st_size > 0
    content, _ = _exec_doc(ws)
    assert content["renderer"] == {"provider": "ffmpeg"}
    assert content["output"]["format"] == "mp4"
    assert content["chapters"][0]["artifact"] == "renders/final/chapter_ch_01.mp4"
    assert content["chapters"][0]["duration"] == 1.2


# ── workspace 集成 ─────────────────────────────────────────────────────

def test_workspace_run_render_execution(monkeypatch, tmp_path):
    """workspace：create → accept → audio → timeline → render-execute 全链。"""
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

    r = ws.run_render_execution()
    assert r["ok"] and r["chapters"] == ["ch_01"]
    assert (tmp_path / "renders" / "final" / "chapter_ch_01.mock").exists()
    content, doc = _exec_doc(tmp_path)
    assert doc["generated_from"] == [{"artifact": "timeline", "version": 1}]
    assert content["chapters"][0]["status"] == "done"
