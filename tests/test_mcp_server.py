"""agent/mcp_server.py 冒烟测试 — 工具注册 + 两段式 + 链路直通。"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agent import mcp_server as srv

EXPECTED_TOOLS = {
    "collect_material", "propose_outline", "select_outline", "write_script",
    "propose_revision", "apply_revision", "plan_scene", "render_preview",
    "propose_finalize", "apply_finalize",
}


def test_tool_registry(tmp_path, monkeypatch):
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    registered = set()
    # FastMCP 工具在 callable 上有 __tool__ 元数据（mcp>=1.x）
    for name in EXPECTED_TOOLS:
        fn = getattr(srv, name)
        assert callable(fn)
        registered.add(name)
    assert registered == EXPECTED_TOOLS


def test_full_chain_via_tools(tmp_path, monkeypatch):
    """工具直通端到端：素材 → 大纲 → 脚本 → 场景 → 预览（无 LLM fallback）。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(srv, "_llm", lambda: None)
    src = tmp_path / "article.md"
    src.write_text("# 权限模式\n\n六种模式控制 Agent 访问项目。", encoding="utf-8")

    r = json.loads(srv.collect_material(str(src)))
    assert r["ok"]
    r = json.loads(srv.propose_outline(target_sec=120))
    assert r["ok"] and len(r["versions"]) == 3
    r = json.loads(srv.select_outline(0))
    assert r["ok"] and r["version"] == 1
    r = json.loads(srv.write_script())
    assert r["ok"]
    r = json.loads(srv.plan_scene("n_001"))
    assert r["ok"] and r["scene"]["type"] in {
        "statement", "comparison", "code", "flow", "timeline", "summary"}
    r = json.loads(srv.render_preview("n_001"))
    assert r["ok"] and r["artifact_id"] == "preview_n_001"


def test_approval_transaction_two_phase(tmp_path, monkeypatch):
    """Approval Transaction：propose 不落盘 → apply 才生效（Revision Cost 语义）。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(srv, "_llm", lambda: None)
    src = tmp_path / "a.md"
    src.write_text("# 主题\n\n正文内容。", encoding="utf-8")
    srv.collect_material(str(src))
    srv.propose_outline(target_sec=90)
    srv.select_outline(0)
    srv.write_script()

    prop = json.loads(srv.propose_revision("n_001", "narration", "更口语化"))
    assert prop["need_user_confirm"] and prop["impact_set"] == ["scene", "audio", "subtitle"]
    assert srv._store().current_version("script") == 1  # propose 未落盘

    r = json.loads(srv.apply_revision(prop["proposal_id"]))
    assert r["ok"] and r["version"] == 2  # apply 生效
    # 修订后 script v2 → 生成 scene 下游
    srv.plan_scene("n_001")
    assert srv._store().is_stale("scene") is False


def test_revision_without_propose_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    r = json.loads(srv.apply_revision("rev_narration_n_001"))
    assert not r["ok"] and "先 propose" in r["error"]


def test_propose_finalize_two_phase(tmp_path, monkeypatch):
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    prop = json.loads(srv.propose_finalize())
    assert prop["need_user_confirm"] and prop["risk"] == "high"
    r = json.loads(srv.apply_finalize())
    assert r["ok"] and r["status"] == "finalized"
