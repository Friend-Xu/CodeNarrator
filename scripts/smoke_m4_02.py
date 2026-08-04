"""M4-02 验收冒烟：真实 CLI + MCP 工具全链（验收 1/2/3）。

用法: python/python.exe scripts/smoke_m4_02.py <workspace_dir>
"""
import json
import sys
from pathlib import Path

WS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("workspace/smoke_m4_02")
SRC = Path("workspace/smoke_m4_02_src.md")


def main():
    import os
    os.environ.setdefault("CODENARRATOR_WORKSPACE", str(WS))
    sys.path.insert(0, ".")
    from src.agent import mcp_server as srv

    SRC.write_text(
        "# 权限模式\n\n## 六种模式\n\nClaude Code 有六种权限模式，"
        "每种模式控制 Agent 对文件系统、命令执行、网络访问的授权边界。\n\n"
        "## 沙盒\n\nWorkspace 模式把写操作限制在工作目录内。\n\n"
        "## 计划模式\n\nPlan 模式先规划再动手，不直接修改文件。\n",
        encoding="utf-8")

    # 1. 剧本段（真实 LLM）
    from src.main import cli
    from click.testing import CliRunner
    runner = CliRunner()
    r = runner.invoke(cli, ["script", "create", "--source", str(SRC),
                            "--workspace", str(WS), "--preset", "technical_explainer"])
    print("== create ==")
    print(r.output[-400:])
    if r.exit_code != 0:
        print("FAIL create", r.exception)
        return 1

    # 2. 验收 1：未 accept → confirmed render 拒绝
    print("\n== 验收 1: 未 accept → confirmed 拒绝 ==")
    r = runner.invoke(cli, ["script", "render", "--workspace", str(WS)])
    print(r.output[-300:])
    assert "未确认的 scene" in r.output, "验收 1 失败"

    # 3. propose + accept 全部 steps（MCP 工具，真实 preset 从 config 读）
    plan = json.loads((WS / "scenes" / "scene_plan.json").read_text(encoding="utf-8"))
    steps = [s["step_id"] for ch in plan["chapters"] for s in ch["steps"]]
    print(f"\n== 验收 2 前置: handoff {len(steps)} steps ==")
    for sid in steps:
        p = json.loads(srv.propose_scene_from_plan(sid))
        assert p["need_user_confirm"], p
        a = json.loads(srv.accept_scene(p["proposal_id"]))
        assert a["ok"], a
        print(f"  {sid}: {p['scene']['type']} -> {a['artifact_id']} v{a['version']}")

    # 4. 验收 2：accept 后 confirmed render 成功
    print("\n== 验收 2: accept 后 confirmed render ==")
    r = runner.invoke(cli, ["script", "render", "--workspace", str(WS)])
    print(r.output[-300:])
    assert (WS / "renders" / "manifest.json").exists()
    assert (WS / "renders" / "ch_01" / "index.html").exists(), "验收 2 失败"

    # 5. 验收 3：scene 修订 v2 → render_manifest stale
    print("\n== 验收 3: scene 修订 → render_manifest stale ==")
    from src.core.artifacts import ArtifactStore
    from src.services.scene_revision import apply_scene_revision
    store = ArtifactStore(str(WS))
    first = steps[0]
    v = apply_scene_revision(store, first, "body",
                             json.dumps([{"kind": "text", "content": "修订正文"}],
                                        ensure_ascii=False))
    print(f"  {first} -> v{v}, render_manifest stale={store.is_stale('render_manifest')}")
    assert store.is_stale("render_manifest") is True, "验收 3 失败"

    print("\n✅ M4-02 验收 1/2/3 全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
