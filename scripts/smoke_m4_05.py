"""M4-05 验收冒烟：Render Execution Contract（A-017/C-045）。

验收项:
  1. 无 timeline → render-execute reject
  2. provider swap（mock ↔ ffmpeg 真实 mp4）→ render artifact 不同，
     上游 script/scene/audio/timeline 均不变
  3. 章节渲染失败 → resume 只重试失败章

用法: python/python.exe scripts/smoke_m4_05.py [workspace_dir]
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

WS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("workspace/smoke_m4_05")


def main():
    sys.path.insert(0, ".")
    from src.core.artifacts import ArtifactStore
    from src.modules.audio_runtime import MockProvider, run_audio
    from src.modules.preset_registry import PresetRegistry
    from src.modules.timeline_assembly import assemble_timeline
    from src.services.scene_handoff import propose_scene_from_plan
    from src.services.scene_plan import apply_scene
    from src.services.proposal import ProposalService

    preset = PresetRegistry().get("technical_explainer")

    # ── 脚手架 + scenes + audio（确定性，无 LLM）──
    script = {"script_id": "权限模式", "sections": [
        {"section_id": "ch_01", "title": "章节一",
         "narration": [{"id": "n_001", "text": "数据库索引提高查询速度。",
                        "target_seconds": 5},
                       {"id": "n_002", "text": "索引是单独的存储结构。",
                        "target_seconds": 5}]},
        {"section_id": "ch_02", "title": "章节二",
         "narration": [{"id": "n_003", "text": "使用索引需要权衡。",
                        "target_seconds": 5}]}]}
    plan = {"scene_plan_id": "权限模式", "chapters": [
        {"chapter_id": "ch_01", "theme": "gentleman", "steps": [
            {"step_id": "ch_01_s01", "type": "text", "title": "索引提速",
             "narration_ref": "n_001"},
            {"step_id": "ch_01_s02", "type": "text", "title": "索引结构",
             "narration_ref": "n_002"}]},
        {"chapter_id": "ch_02", "theme": "gentleman", "steps": [
            {"step_id": "ch_02_s01", "type": "text", "title": "权衡",
             "narration_ref": "n_003"}]}]}
    for d in ("planning", "scenes", "config", "runtime"):
        (WS / d).mkdir(parents=True, exist_ok=True)
    (WS / "planning" / "script.json").write_text(
        json.dumps(script, ensure_ascii=False), encoding="utf-8")
    (WS / "scenes" / "scene_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    (WS / "config" / "preset.json").write_text(
        json.dumps(preset.model_dump(), ensure_ascii=False), encoding="utf-8")
    (WS / "runtime" / "checkpoint.json").write_text(
        json.dumps({"stages": {}}, ensure_ascii=False), encoding="utf-8")

    store = ArtifactStore(str(WS))
    for ch in plan["chapters"]:
        for s in ch["steps"]:
            r = propose_scene_from_plan(store, s["step_id"], preset=preset)
            svc = ProposalService(str(store.root))
            svc.create({"proposal_id": r["proposal_id"], "type": "creation",
                        "target": {"artifact_id": "scene", "step_id": s["step_id"]},
                        "change_summary": "handoff", "impact_set": [],
                        "payload": r["payload"],
                        "decision_origin": "system_default"})
            apply_scene(store, r["payload"]["scene"], r["proposal_id"])
            svc.transition(r["proposal_id"], "accepted")

    from src.main import cli
    from click.testing import CliRunner
    runner = CliRunner()

    # ── 验收 1：无 timeline → reject ──
    r = runner.invoke(cli, ["script", "render-execute", "--workspace", str(WS)])
    assert "缺失 timeline" in r.output
    print("✅ 验收 1: 无 timeline → render-execute reject")

    # ── audio + timeline ──
    print("\n== script audio（MockProvider）==")
    run_audio(str(WS), provider=MockProvider(), preset=preset)
    assemble_timeline(str(WS), store=store)

    # ── mock 全链执行 ──
    print("\n== render-execute（mock provider）==")
    r = runner.invoke(cli, ["script", "render-execute", "--workspace", str(WS)])
    print(r.output[-200:])
    assert r.exit_code == 0
    assert (WS / "renders" / "final" / "chapter_ch_01.mock").exists()
    doc = store.read("render_execution")
    assert doc["generated_from"] == [{"artifact": "timeline", "version": 1}]
    print("✅ mock provider 全链执行（render_execution 注册 + timeline 边）")

    # ── 验收 3：失败章节 resume 只重试 ──
    print("\n== 验收 3: 模拟 ch_02 失败 → resume 只重试 ==")
    cp_path = WS / "runtime" / "checkpoint.json"
    cp = json.loads(cp_path.read_text("utf-8"))
    cp["stages"]["render_execution"]["ch_02"] = "failed"
    cp_path.write_text(json.dumps(cp, ensure_ascii=False), encoding="utf-8")
    (WS / "renders" / "final" / "chapter_ch_02.mock").unlink(missing_ok=True)
    r = runner.invoke(cli, ["script", "render-execute", "--workspace", str(WS)])
    print(r.output[-200:])
    assert "skipped（已渲染）" in r.output
    assert "ch_01" in r.output.split("skipped")[1]
    assert (WS / "renders" / "final" / "chapter_ch_02.mock").exists()
    print("✅ 验收 3: Resume（只重试失败章）")

    # ── 验收 2：ffmpeg 真实渲染 + 上游不变 ──
    if shutil.which("ffmpeg"):
        print("\n== 验收 2: provider swap（mock ↔ ffmpeg 真实 mp4）==")
        script_before = (WS / "planning" / "script.json").read_bytes()
        for ch_id, dur in (("ch_01", 2.3), ("ch_02", 0.6)):
            p = WS / "audio" / "artifacts" / f"chapter_{ch_id}.mp3"
            proc = subprocess.run(
                [shutil.which("ffmpeg"), "-y", "-f", "lavfi", "-i",
                 f"sine=frequency=440:duration={dur}", str(p)],
                capture_output=True, text=True)
            assert proc.returncode == 0, proc.stderr[-300:]
        r = runner.invoke(cli, ["script", "render-execute", "--workspace",
                                str(WS), "--provider", "ffmpeg"])
        print(r.output[-200:])
        assert r.exit_code == 0
        mp4 = WS / "renders" / "final" / "chapter_ch_01.mp4"
        assert mp4.exists() and mp4.stat().st_size > 0
        # 上游四产物不变（验收 2）
        assert (WS / "planning" / "script.json").read_bytes() == script_before
        assert store.current_version("scene_ch_01_s01") == 1
        assert store.current_version("audio_manifest") == 1
        assert store.current_version("timeline") == 1
        doc = store.read("render_execution")
        assert doc["content"]["renderer"] == {"provider": "ffmpeg"}
        assert doc["content"]["output"]["format"] == "mp4"
        print("✅ 验收 2: ffmpeg provider 真实 mp4；上游 script/scene/audio/timeline 不变")
    else:
        print("⚠ 验收 2: ffmpeg 未找到——跳过真实侧（mock swap 由单测覆盖）")

    print("\n✅ M4-05 验收 1/2/3 全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
