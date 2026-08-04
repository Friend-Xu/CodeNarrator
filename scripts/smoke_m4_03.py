"""M4-03 验收冒烟：真实 CLI 全链（验收 1/2/3）。

用法: python/python.exe scripts/smoke_m4_03.py <workspace_dir>
"""
import json
import sys
from pathlib import Path

WS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("workspace/smoke_m4_03")
SRC = Path("workspace/smoke_m4_03_src.md")


def main():
    import os
    os.environ.setdefault("CODENARRATOR_WORKSPACE", str(WS))
    sys.path.insert(0, ".")
    from src.agent import mcp_server as srv

    SRC.write_text(
        "# 权限模式\n\n## 六种模式\n\nClaude Code 有六种权限模式，"
        "每种模式控制 Agent 对文件系统的授权边界。\n\n"
        "## 沙盒\n\nWorkspace 模式把写操作限制在工作目录内。\n",
        encoding="utf-8")

    from src.main import cli
    from click.testing import CliRunner
    runner = CliRunner()
    r = runner.invoke(cli, ["script", "create", "--source", str(SRC),
                            "--workspace", str(WS), "--preset", "technical_explainer"])
    print("== create ==")
    print(r.output[-200:])
    assert r.exit_code == 0

    # 验收 3 前置：无 audio → confirmed reject
    plan = json.loads((WS / "scenes" / "scene_plan.json").read_text(encoding="utf-8"))
    steps = [s["step_id"] for ch in plan["chapters"] for s in ch["steps"]]
    for sid in steps:
        p = json.loads(srv.propose_scene_from_plan(sid))
        a = json.loads(srv.accept_scene(p["proposal_id"]))
        assert a["ok"]
    r = runner.invoke(cli, ["script", "render", "--workspace", str(WS)])
    print("\n== 验收 3a: scene 已确认但无 audio → reject ==")
    print(r.output[-200:])
    assert "缺失音频" in r.output

    # 验收 1：script audio（真实 Edge TTS）→ script 不被修改
    before = (WS / "planning" / "script.json").read_bytes()
    print("\n== script audio（真实 Edge TTS）==")
    r = runner.invoke(cli, ["script", "audio", "--workspace", str(WS)])
    print(r.output[-300:])
    assert r.exit_code == 0
    after = (WS / "planning" / "script.json").read_bytes()
    assert before == after, "验收 1 失败：script 被修改"
    print("\n✅ 验收 1: Artifact Boundary（script 未修改）")
    from src.core.artifacts import ArtifactStore
    am = ArtifactStore(str(WS)).read("audio_manifest")["content"]  # C-044 ④ 版本化
    print(f"  voice: {am['voice_identity']['voice_id']} ({am['voice_identity']['provider']})")
    print(f"  chapters: {len(am['chapters'])}")

    # 验收 2：模拟一章失败 → resume 只重试该章
    print("\n== 验收 2: 模拟 ch_01 失败 → resume 只重试 ==")
    cp_path = WS / "runtime" / "checkpoint.json"
    cp = json.loads(cp_path.read_text("utf-8"))
    cp["stages"]["audio_generate"]["ch_01"] = "failed"
    cp_path.write_text(json.dumps(cp, ensure_ascii=False), encoding="utf-8")
    art = WS / "audio" / "artifacts" / "chapter_ch_01.mp3"
    art.unlink(missing_ok=True)
    r = runner.invoke(cli, ["script", "audio", "--workspace", str(WS)])
    print(r.output[-200:])
    assert "skipped（已生成）" in r.output  # 其余章节 skip
    assert "ch_01" not in r.output.split("failed")[1][:50] if "failed" in r.output else True
    assert art.exists()  # ch_01 重新生成
    print("✅ 验收 2: Resume（只重试失败章）")

    # M4-04 前置：时间事实层（confirmed render 的 timeline gate，A-016）
    print("\n== M4-04 前置: script timeline（确定性组装）==")
    r = runner.invoke(cli, ["script", "timeline", "--workspace", str(WS)])
    print(r.output[-200:])
    assert r.exit_code == 0

    # 验收 3b：有 audio → confirmed render 成功
    print("\n== 验收 3b: 有 audio → confirmed render ==")
    r = runner.invoke(cli, ["script", "render", "--workspace", str(WS)])
    print(r.output[-200:])
    assert r.exit_code == 0
    manifest = json.loads((WS / "renders" / "manifest.json").read_text("utf-8"))
    assert manifest["chapters"][0]["audio_ref"].startswith("audio/artifacts/")
    assert manifest["chapters"][0]["narration_ref"] == "script/ch_01"  # 来源不覆盖
    print("✅ 验收 3: Manifest Integration（audio_ref 接线）")

    print("\n✅ M4-03 验收 1/2/3 全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
