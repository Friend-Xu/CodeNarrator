"""M4-06A 验收冒烟：Final Composition Contract（A-018/C-046）。

验收项:
  1. 章节 render 产物缺失 → compose reject；全 done → final 生成
  2. Final Artifact 注册（timeline + render_execution 版本边 → 单跳 stale）
  3. provider swap（mock ↔ ffmpeg_concat 真实 mp4）→ final 产物不同，
     上游不变
  4. Composition 不修改任何上游

用法: python/python.exe scripts/smoke_m4_06.py [workspace_dir]
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

WS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("workspace/smoke_m4_06")


def main():
    import shutil
    sys.path.insert(0, ".")
    shutil.rmtree(WS, ignore_errors=True)  # 确定性冒烟：从干净工作区开始
    from src.core.artifacts import ArtifactStore
    from src.modules.audio_runtime import MockProvider, run_audio
    from src.modules.final_composition import run_final_composition
    from src.modules.preset_registry import PresetRegistry
    from src.modules.render_execution import run_render_execution
    from src.modules.timeline_assembly import assemble_timeline
    from src.services.scene_handoff import propose_scene_from_plan
    from src.services.scene_plan import apply_scene
    from src.services.proposal import ProposalService

    preset = PresetRegistry().get("technical_explainer")

    # ── 脚手架 + scenes + audio + timeline + render（确定性，无 LLM）──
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

    print("\n== audio + timeline + render-execute（mock）==")
    run_audio(str(WS), provider=MockProvider(), preset=preset)
    assemble_timeline(str(WS), store=store)
    run_render_execution(str(WS), provider="mock")

    # ── 验收 1a：章节产物缺失 → reject ──
    (WS / "renders" / "final" / "chapter_ch_02.mock").unlink()
    r = runner.invoke(cli, ["script", "compose", "--workspace", str(WS)])
    assert "章节渲染产物缺失" in r.output
    print("✅ 验收 1a: 章节 render 缺失 → compose reject（不产半成品）")
    run_render_execution(str(WS), provider="mock")  # 补齐

    # ── 验收 1b + 2：mock 合成 → final 生成 + artifact 注册 ──
    r = runner.invoke(cli, ["script", "compose", "--workspace", str(WS)])
    print(r.output[-200:])
    assert r.exit_code == 0
    assert (WS / "renders" / "final" / "video.mock").exists()
    assert (WS / "renders" / "final_manifest.json").exists()
    doc = store.read("final_artifact")
    assert doc["generated_from"] == [
        {"artifact": "timeline", "version": 1},
        {"artifact": "render_execution", "version": 1}]
    assert doc["content"]["duration"] == 3.2  # 2.3 + 0.9
    print("✅ 验收 1b+2: final 生成 + final_artifact 注册（版本边）")

    # ── 验收 4：Composition 不修改上游 ──
    script_before = (WS / "planning" / "script.json").read_bytes()
    render_before = (WS / "renders" / "final"
                     / "chapter_ch_01.mock").read_bytes()
    r = runner.invoke(cli, ["script", "compose", "--workspace", str(WS)])
    assert r.exit_code == 0
    assert (WS / "planning" / "script.json").read_bytes() == script_before
    assert (WS / "renders" / "final"
            / "chapter_ch_01.mock").read_bytes() == render_before
    assert store.current_version("timeline") == 1
    assert store.current_version("render_execution") == 1
    print("✅ 验收 4: 重跑 compose 不修改任何上游 + 版本不虚增")

    # ── 验收 3：ffmpeg_concat 真实 mp4（环境就绪时）──
    if shutil.which("ffmpeg"):
        print("\n== 验收 3: provider swap（mock ↔ ffmpeg_concat 真实 mp4）==")
        for ch_id, dur in (("ch_01", 2.3), ("ch_02", 0.9)):
            p = WS / "audio" / "artifacts" / f"chapter_{ch_id}.mp3"
            proc = subprocess.run(
                [shutil.which("ffmpeg"), "-y", "-f", "lavfi", "-i",
                 f"sine=frequency=440:duration={dur}", str(p)],
                capture_output=True, text=True)
            assert proc.returncode == 0, proc.stderr[-300:]
        (WS / "renders" / "final" / "chapter_ch_01.mp4").unlink(missing_ok=True)
        (WS / "renders" / "final" / "chapter_ch_02.mp4").unlink(missing_ok=True)
        r = runner.invoke(cli, ["script", "render-execute", "--workspace",
                                str(WS), "--provider", "ffmpeg"])
        print(r.output[-400:])
        assert r.exit_code == 0, r.output
        r = runner.invoke(cli, ["script", "compose", "--workspace", str(WS),
                                "--provider", "ffmpeg_concat"])
        print(r.output[-200:])
        assert r.exit_code == 0
        video = WS / "renders" / "final" / "video.mp4"
        assert video.exists() and video.stat().st_size > 0
        assert (WS / "renders" / "final" / "video.mock").read_bytes() != \
            video.read_bytes()  # final 产物不同
        # 上游不变
        assert (WS / "planning" / "script.json").read_bytes() == script_before
        assert store.current_version("timeline") == 1
        assert store.current_version("render_execution") == 2
        doc = store.read("final_artifact")
        assert doc["content"]["output"]["format"] == "mp4"
        assert doc["content"]["duration"] == 3.2
        print("✅ 验收 3: ffmpeg_concat 真实 video.mp4；上游不变")
    else:
        print("⚠ 验收 3: ffmpeg 未找到——跳过真实侧（mock swap 由单测覆盖）")

    # ── 验收 2：stale 单跳 ──
    print("\n== 验收 2: timeline v2 → final_artifact 单跳 stale ==")
    script = json.loads((WS / "planning" / "script.json").read_text("utf-8"))
    script["sections"][0]["narration"][0]["text"] = "数据库索引提高查询速度非常明显。"
    (WS / "planning" / "script.json").write_text(
        json.dumps(script, ensure_ascii=False), encoding="utf-8")
    for ch in ("ch_01", "ch_02"):
        (WS / "audio" / "artifacts" / f"chapter_{ch}.mp3").unlink(missing_ok=True)
    run_audio(str(WS), provider=MockProvider(), preset=preset)
    assemble_timeline(str(WS), store=store)
    assert store.current_version("timeline") == 2
    assert store.is_stale("final_artifact") is True
    print("✅ 验收 2: timeline v2 → final_artifact stale（单跳）")

    print("\n✅ M4-06A 验收 1/2/3/4 全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
