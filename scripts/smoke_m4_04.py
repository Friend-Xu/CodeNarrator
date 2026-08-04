"""M4-04 验收冒烟：确定性全链（无 LLM，MockProvider）——A-016/C-044。

验收项:
  1. scene v1→v2 → timeline stale（C-036 单跳；重组装边刷新不 bump）
  2. audio 重生成 → audio_manifest vN+1 → timeline stale
  3. subtitle track = boundaries projection（非 LLM）
  4. scene allocation 确定性（text_ratio）+ status:"estimated"
  5. 无 timeline → build_confirmed_manifest() reject；有 → 消费（timeline 边）

用法: python/python.exe scripts/smoke_m4_04.py [workspace_dir]
"""
import json
import sys
from pathlib import Path

WS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("workspace/smoke_m4_04")


def main():
    sys.path.insert(0, ".")
    from src.core.artifacts import ArtifactStore
    from src.modules.audio_runtime import MockProvider, run_audio
    from src.modules.preset_registry import PresetRegistry
    from src.modules.render_manifest import build_confirmed_manifest
    from src.modules.timeline_assembly import assemble_timeline
    from src.services.scene_handoff import propose_scene_from_plan
    from src.services.scene_plan import apply_scene
    from src.services.proposal import ProposalService
    from src.services.scene_revision import apply_scene_revision

    preset = PresetRegistry().get("technical_explainer")

    # ── 脚手架（确定性 workspace，无 LLM）──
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

    # ── audio 生成 ──
    print("\n== script audio（MockProvider）==")
    run_audio(str(WS), provider=MockProvider(), preset=preset)

    # ── 验收 5a：无 timeline → confirmed reject ──
    try:
        build_confirmed_manifest(str(WS / "scenes" / "scene_plan.json"),
                                 str(WS), preset, store=store)
        raise SystemExit("验收 5a 失败：无 timeline 应 reject")
    except ValueError as e:
        assert "缺失 timeline" in str(e)
    print("✅ 验收 5a: 无 timeline → confirmed reject")

    # ── timeline 组装 ──
    r = assemble_timeline(str(WS), store=store)
    assert r["status"] == "written"
    tl = store.read("timeline")["content"]
    scene = next(t for t in tl["tracks"] if t["type"] == "scene")
    audio = next(t for t in tl["tracks"] if t["type"] == "audio")
    sub = next(t for t in tl["tracks"] if t["type"] == "subtitle")

    # 验收 4：text_ratio 确定性 + estimated
    assert tl["metadata"]["scene_allocation"] == {
        "method": "text_ratio", "status": "estimated"}
    ch1_dur = 23 * 0.1  # 12 字 + 11 字 = 23 字 → 2.3s
    assert abs(ch1_dur - audio["items"][0]["end"]) < 1e-6
    print("✅ 验收 4: scene allocation = text_ratio（status: estimated）")

    # 验收 3：subtitle = boundaries projection（文本来自 script，非 LLM）
    assert sub["items"][0]["ref"] == "script/ch_01/n_001"
    assert sub["items"][0]["text"] == "数据库索引提高查询速度。"
    print("✅ 验收 3: subtitle track = boundaries projection")

    # 全局连续时间线：ch_02 起始 = ch_01 时长
    assert abs(audio["items"][1]["start"] - ch1_dur) < 1e-6
    assert scene["items"][2]["start"] == audio["items"][1]["start"]

    # ── 验收 1：scene 修订 v2 → timeline stale → 重组装闭合 ──
    print("\n== scene revision（ch_01_s01 body → v2）==")
    apply_scene_revision(store, "ch_01_s01", "body",
                         json.dumps([{"kind": "text", "content": "修订正文"}],
                                    ensure_ascii=False))
    assert store.is_stale("timeline") is True
    print("✅ 验收 1a: scene v1→v2 → timeline stale（单跳）")
    r = assemble_timeline(str(WS), store=store)
    assert r["status"] == "edges_updated"
    assert store.current_version("timeline") == 1  # 内容不变不 bump
    assert store.is_stale("timeline") is False
    print("✅ 验收 1b: 重组装 → 边刷新 v2，版本不 bump，stale 闭合")

    # ── 验收 2：audio 重生成 → manifest v2 → timeline stale ──
    print("\n== audio 重生成（删除 ch_02 产物 → resume）==")
    (WS / "audio" / "artifacts" / "chapter_ch_02.mp3").unlink()
    run_audio(str(WS), provider=MockProvider(), preset=preset)
    assert store.current_version("audio_manifest") == 2
    assert store.is_stale("timeline") is True
    print("✅ 验收 2a: audio 重生成 → audio_manifest v2 → timeline stale")
    assemble_timeline(str(WS), store=store)
    assert store.is_stale("timeline") is False
    print("✅ 验收 2b: 重组装闭合（单跳，无级联）")

    # ── 验收 5b：有 timeline → confirmed manifest 消费（timeline 边）──
    print("\n== confirmed render manifest ==")
    path = build_confirmed_manifest(str(WS / "scenes" / "scene_plan.json"),
                                    str(WS), preset, store=store)
    doc = store.read("render_manifest")
    assert doc["generated_from"][-1] == {"artifact": "timeline", "version": 1}
    print(f"✅ 验收 5b: manifest 消费 timeline（{path}）")

    # ── 防假 stale：重跑 timeline 不 bump ──
    assert assemble_timeline(str(WS), store=store)["status"] == "skipped"
    assert store.current_version("timeline") == 1
    print("✅ reconcile: 内容不变重跑 → skipped，版本稳定")

    print("\n✅ M4-04 验收 1/2/3/4/5 全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
