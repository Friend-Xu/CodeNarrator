"""agent/mcp_server.py 冒烟测试 — 工具注册 + 两段式 + 链路直通。"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agent import mcp_server as srv

EXPECTED_TOOLS = {
    "collect_material", "propose_outline", "select_outline", "write_script",
    "rewrite_script_step_narration", "propose_revision", "apply_revision",
    "propose_scene", "propose_scene_from_plan", "accept_scene",
    "propose_scene_revision",
    "apply_scene_revision", "render_preview", "propose_finalize", "apply_finalize",
    "list_material_requests", "resolve_material_request", "upload_material",
    "review_knowledge_fact", "material_delete_preview", "remove_material",
    "approve_step", "create_project", "open_project", "list_projects",
    "generate_audio", "generate_subtitle", "evaluate_quality",
    "propose_voice_identity", "accept_voice_identity", "propose_voice_expression",
    "accept_voice_expression", "propose_visual_direction", "accept_visual_direction",
    "reject_proposal",
}


def _seed_knowledge(srv, fact_id="f_001"):
    """无 LLM 环境播种知识：提取失败不再产占位事实（2026-08-04）→
    流程测试在 collect 后显式建立知识前提，供 propose_outline 使用。"""
    srv._store().write("knowledge", {
        "title": "权限模式",
        "facts": [{"id": fact_id, "statement": "六种模式控制 Agent 访问项目",
                   "source_ref": "a.md", "material_id": "mat_001"}],
        "excluded_ids": [],
    }, generated_from=[{"artifact": "material", "version": 1}])


def test_tool_registry(tmp_path, monkeypatch):
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    registered = set()
    # FastMCP 工具在 callable 上有 __tool__ 元数据（mcp>=1.x）
    for name in EXPECTED_TOOLS:
        fn = getattr(srv, name)
        assert callable(fn)
        registered.add(name)
    assert registered == EXPECTED_TOOLS


def test_propose_outline_single_strategy_via_tool(tmp_path, monkeypatch):
    """2026-08-04 裁决：GUI 选版式 → propose_outline(strategy) 只产 1 版提案。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(srv, "_llm", lambda: None)
    src = tmp_path / "article.md"
    src.write_text("# 权限模式\n\n六种模式控制 Agent 访问。", encoding="utf-8")
    srv.collect_material(str(src))
    _seed_knowledge(srv)

    r = json.loads(srv.propose_outline(target_sec=120, strategy="按痛点"))
    assert r["ok"] and len(r["versions"]) == 1
    assert r["versions"][0]["strategy"] == "按痛点"

    r = json.loads(srv.propose_outline(target_sec=120, strategy="不存在的版式"))
    assert not r["ok"] and "未知大纲版式" in r["error"]


def test_full_chain_via_tools(tmp_path, monkeypatch):
    """工具直通端到端：素材 → 大纲 → 脚本 → 场景 → 预览（无 LLM fallback）。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(srv, "_llm", lambda: None)
    src = tmp_path / "article.md"
    src.write_text("# 权限模式\n\n六种模式控制 Agent 访问项目。", encoding="utf-8")

    r = json.loads(srv.collect_material(str(src)))
    _seed_knowledge(srv)
    assert r["ok"]
    r = json.loads(srv.propose_outline(target_sec=120))
    assert r["ok"] and len(r["versions"]) == 3
    r = json.loads(srv.select_outline(0))
    assert r["ok"] and r["version"] == 1
    r = json.loads(srv.write_script())
    assert r["ok"]
    # Scene 创建治理（M3 Phase 1）：候选 → Proposal → Human accept
    r = json.loads(srv.propose_scene("n_001"))
    assert r["need_user_confirm"] and r["scene"]["type"] in {
        "statement", "comparison", "code", "flow", "timeline", "summary"}
    assert srv._store().read("scene") is None  # propose 不落资产
    r = json.loads(srv.accept_scene(r["proposal_id"]))
    assert r["ok"] and r["version"] == 1
    assert srv._store().read("scene")["generated_from"][0]["artifact"] == "script"
    r = json.loads(srv.render_preview("n_001"))
    assert r["ok"] and r["artifact_id"] == "preview_n_001"


def _seed_module_plan(srv, tmp_path, step_id="ch_01_s01"):
    """M4-02 模块管线 workspace：scene_plan + planning/script + config/preset。"""
    import json
    ws = tmp_path / "ws"
    ws.mkdir(parents=True, exist_ok=True)
    plan = {"scene_plan_id": "权限模式", "chapters": [{
        "chapter_id": "ch_01", "theme": "gentleman",
        "steps": [{"step_id": step_id, "type": "text", "title": "权限模式概述",
                   "narration_ref": "n_001"}]}]}
    (ws / "scenes").mkdir(parents=True, exist_ok=True)
    (ws / "scenes" / "scene_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    script = {"script_id": "权限模式", "sections": [{
        "section_id": "ch_01", "title": "章节一",
        "narration": [{"id": "n_001", "text": "六种模式控制访问。",
                       "target_seconds": 8}]}]}
    (ws / "planning").mkdir(parents=True, exist_ok=True)
    (ws / "planning" / "script.json").write_text(
        json.dumps(script, ensure_ascii=False), encoding="utf-8")
    (ws / "config").mkdir(parents=True, exist_ok=True)
    from src.modules.preset_registry import PresetRegistry
    (ws / "config" / "preset.json").write_text(
        json.dumps(PresetRegistry().get("technical_explainer").model_dump(),
                   ensure_ascii=False), encoding="utf-8")
    return ws


def test_propose_scene_from_plan_tool(tmp_path, monkeypatch):
    """M4-02：propose_scene_from_plan → Proposal(system_default) → accept
    → per-step 资产 scene_<step_id> v1（不落 M1 单资产）。"""
    ws = _seed_module_plan(srv, tmp_path)
    monkeypatch.setattr(srv, "_workspace_dir", str(ws))

    r = json.loads(srv.propose_scene_from_plan("ch_01_s01"))
    assert r["need_user_confirm"] and r["proposal_id"] == "cr_scene_ch_01_s01"
    assert r["scene"]["type"] == "statement"
    assert r["visual_direction"]["layout"] == "split"  # preset 快照
    assert srv._store().read("scene_ch_01_s01") is None  # 不落资产（C-027）

    from src.services.proposal import ProposalService
    prop = ProposalService(str(ws)).get("cr_scene_ch_01_s01")
    assert prop["decision_origin"] == "system_default"

    r = json.loads(srv.accept_scene("cr_scene_ch_01_s01"))
    assert r["ok"] and r["version"] == 1 and r["artifact_id"] == "scene_ch_01_s01"
    assert srv._store().read("scene_ch_01_s01")["content"]["type"] == "statement"
    assert srv._store().read("scene") is None  # M1 单资产不受影响


def test_propose_scene_from_plan_no_plan(tmp_path, monkeypatch):
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    r = json.loads(srv.propose_scene_from_plan("ch_01_s01"))
    assert not r["ok"] and "scene_plan" in r["error"]


def test_propose_scene_from_plan_unknown_step(tmp_path, monkeypatch):
    ws = _seed_module_plan(srv, tmp_path)
    monkeypatch.setattr(srv, "_workspace_dir", str(ws))
    r = json.loads(srv.propose_scene_from_plan("ch_99_s99"))
    assert not r["ok"] and "无 step" in r["error"]


def test_approval_transaction_two_phase(tmp_path, monkeypatch):
    """Approval Transaction：propose 不落盘 → apply 才生效（Revision Cost 语义）。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(srv, "_llm", lambda: None)
    src = tmp_path / "a.md"
    src.write_text("# 主题\n\n正文内容。", encoding="utf-8")
    srv.collect_material(str(src))
    _seed_knowledge(srv)
    srv.propose_outline(target_sec=90)
    srv.select_outline(0)
    srv.write_script()

    prop = json.loads(srv.propose_revision("n_001", "narration", "更口语化"))
    assert prop["need_user_confirm"] and prop["impact_set"] == ["scene", "audio", "subtitle"]
    assert srv._store().current_version("script") == 1  # propose 未落盘

    r = json.loads(srv.apply_revision(prop["proposal_id"]))
    assert r["ok"] and r["version"] == 2  # apply 生效
    # 修订后 script v2 → 生成 scene 下游
    p = json.loads(srv.propose_scene("n_001"))
    json.loads(srv.accept_scene(p["proposal_id"]))
    assert srv._store().is_stale("scene") is False


def test_revision_without_propose_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    r = json.loads(srv.apply_revision("rev_narration_n_001"))
    assert not r["ok"] and "未知提案" in r["error"]


def test_rewrite_candidate_then_propose_merges(tmp_path, monkeypatch):
    """A-007：rewrite 产候选（不落盘）→ propose 合并 candidate/validation 进提案。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(srv, "_llm", lambda: None)
    src = tmp_path / "a.md"
    src.write_text("# 主题\n\n正文内容。", encoding="utf-8")
    srv.collect_material(str(src))
    _seed_knowledge(srv)
    srv.propose_outline(target_sec=90)
    srv.select_outline(0)
    srv.write_script()

    # 候选生成：模板模式 → 候选=原文 + warning，不落盘
    r = json.loads(srv.rewrite_script_step_narration("n_001", "更口语"))
    assert r["ok"] and r["candidate"]["old_value"] == r["candidate"]["new_value"]
    assert r["validation"]["entity_integrity"] == "pass"
    assert r["validation"]["source_constraint"] == "checked"
    assert "模板模式" in r["warning"]
    assert srv._store().current_version("script") == 1  # 候选不落盘

    # propose 自动合并候选（契约校验通过，target 结构化，payload 承载）
    prop = json.loads(srv.propose_revision("n_001", "narration",
                                          r["candidate"]["new_value"]))
    assert prop["need_user_confirm"]
    assert prop["target"] == {"artifact_id": "script", "step_id": "n_001",
                              "field": "narration"}
    assert prop["payload"]["old_value"] == prop["payload"]["new_value"]
    assert prop["validation"]["source_constraint"] == "checked"

    r = json.loads(srv.apply_revision(prop["proposal_id"]))
    assert r["ok"] and r["version"] == 2


def test_rewrite_candidate_rejected_on_validation_fail(tmp_path, monkeypatch):
    """LLM 候选删掉技术实体 → 校验失败拒绝产出（error，无 candidate）。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    src = tmp_path / "a.md"
    src.write_text("# 主题\n\n正文内容。", encoding="utf-8")

    class _BadLLM:
        def chat(self, *, messages, system, max_tokens=300):
            return "只讲连接工具，不提协议"

    monkeypatch.setattr(srv, "_llm", lambda: _BadLLM())
    srv.collect_material(str(src))
    _seed_knowledge(srv)
    srv.propose_outline(target_sec=90)
    srv.select_outline(0)
    srv.write_script()
    # 造一个含技术实体的 narration 触发实体校验
    sc = srv._store().read("script")
    sc["content"]["chapters"][0]["steps"][0]["narration"] = "使用 MCP 协议连接外部工具"
    srv._store().write("script", sc["content"])

    r = json.loads(srv.rewrite_script_step_narration("n_001", "更口语"))
    assert not r["ok"] and "校验未通过" in r["error"]


def test_propose_finalize_two_phase(tmp_path, monkeypatch):
    """M2 Commit 6：propose 不落资产（E-001）→ apply 创建 final 资产（E-002）。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    store = srv._store()
    store.write("material", {"title": "权限模式教程"})
    store.write("scene", {"type": "statement", "step_id": "n_001"})

    prop = json.loads(srv.propose_finalize())
    assert prop["need_user_confirm"] and prop["risk"] == "high"
    assert store.current_version("final") == 0  # E-001：propose 不落资产

    r = json.loads(srv.apply_finalize(prop["proposal_id"]))
    assert r["ok"] and r["artifact_id"] == "final" and r["version"] == 1
    assert store.read("final")["status"] == "approved"

    r = json.loads(srv.apply_finalize(prop["proposal_id"]))  # 重复 apply → 拒绝
    assert not r["ok"] and "已应用" in r["error"]


def test_approve_step_no_version_bump_no_false_stale(tmp_path, monkeypatch):
    """P1 Case 3：approve → Runtime 状态转移；版本不变 → 下游不假失效。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(srv, "_llm", lambda: None)
    src = tmp_path / "a.md"
    src.write_text("# 主题\n\n正文内容。", encoding="utf-8")
    srv.collect_material(str(src))
    _seed_knowledge(srv)
    srv.propose_outline(target_sec=90)
    srv.select_outline(0)
    srv.write_script()
    p = json.loads(srv.propose_scene("n_001"))
    json.loads(srv.accept_scene(p["proposal_id"]))

    r = json.loads(srv.approve_step("n_001"))
    assert r["ok"] and r["status"] == "approved" and r["version"] == 1
    sc = srv._store().read("script")
    assert sc["content"]["chapters"][0]["steps"][0]["status"] == "approved"
    assert sc["content"]["chapters"][0]["steps"][1].get("status", "draft") == "draft"
    assert sc["status"] == "draft"  # 步骤级批准不改资产级状态
    assert srv._store().current_version("script") == 1  # 版本不变
    assert srv._store().is_stale("scene") is False  # 无假失效


def test_material_request_three_actions_via_tools(tmp_path, monkeypatch):
    """P1 Case 1/2：scene 引用 → 请求 open → 三动作 → 刷新后状态保持。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(srv, "_llm", lambda: None)
    store = srv._store()
    store.write("scene", {"type": "statement", "step_id": "n_001",
                          "body": [{"kind": "reference", "source": "material/arch",
                                    "content": "架构图"}]})

    r = json.loads(srv.list_material_requests())
    assert r["ok"] and r["requests"][0]["status"] == "open"

    r = json.loads(srv.resolve_material_request("mr_material/arch", "skip", note="占位符"))
    assert r["ok"] and r["status"] == "skipped"
    r = json.loads(srv.list_material_requests())
    assert r["requests"][0]["status"] == "skipped"  # 刷新保持

    src = tmp_path / "arch.png"
    src.write_bytes(b"x")
    r = json.loads(srv.upload_material("mr_material/arch", str(src)))
    assert r["ok"] and r["status"] == "resolved"
    assert (store.root / "assets" / "mr_material_arch_arch.png").exists()


def test_project_lifecycle_via_tools(tmp_path, monkeypatch):
    """P2 Case 1/3：创建（bootstrap）→ 拒绝覆盖 → 列表 → 切换。"""
    base = tmp_path / "base"
    base.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(srv, "_workspace_dir", str(base / "demo"))

    r = json.loads(srv.create_project("new_proj"))
    assert r["ok"] and r["project_name"] == "new_proj"
    ws = base / "new_proj"
    assert (ws / "project.json").exists() and (ws / "session").is_dir()
    assert srv._workspace_dir == str(ws)  # 创建后自动切换

    (ws / "x.txt").write_text("x", encoding="utf-8")
    r = json.loads(srv.create_project("new_proj"))
    assert not r["ok"] and "拒绝覆盖" in r["error"]  # 非空 → 不覆盖

    r = json.loads(srv.list_projects())
    assert r["ok"] and any(p["name"] == "new_proj" for p in r["projects"])

    r = json.loads(srv.open_project(str(base / "demo")))
    assert not r["ok"] and "project.json" in r["error"]  # 非项目目录

    (ws / "x.txt").unlink()
    r = json.loads(srv.open_project(str(ws)))
    assert r["ok"] and srv._workspace_dir == str(ws)  # 重启恢复入口


def test_generate_audio_via_tool(tmp_path, monkeypatch):
    """M2 Commit 3：generate_audio 工具（mock TTS）→ audio 资产 + step.audio 指针。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(srv, "_llm", lambda: None)
    monkeypatch.setattr(srv, "_tts", lambda: _mk_mock_tts())
    src = tmp_path / "a.md"
    src.write_text("# 主题\n\n正文内容。", encoding="utf-8")
    srv.collect_material(str(src))
    _seed_knowledge(srv)
    srv.propose_outline(target_sec=90)
    srv.select_outline(0)
    srv.write_script()

    r = json.loads(srv.generate_audio("n_001"))
    assert r["ok"] and r["artifact_id"] == "audio_n_001" and r["version"] == 1
    doc = srv._store().read("audio_n_001")
    assert doc["generated_from"] == [{"artifact": "script", "version": 1}]
    sc = srv._store().read("script")
    assert sc["content"]["chapters"][0]["steps"][0]["audio"] == {"artifact_id": "audio_n_001"}


def test_generate_subtitle_via_tool(tmp_path, monkeypatch):
    """M2 Commit 4：generate_subtitle 工具 → subtitle 资产（generated_from audio）。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(srv, "_llm", lambda: None)
    monkeypatch.setattr(srv, "_tts", lambda: _mk_mock_tts())
    src = tmp_path / "a.md"
    src.write_text("# 主题\n\n正文内容。", encoding="utf-8")
    srv.collect_material(str(src))
    _seed_knowledge(srv)
    srv.propose_outline(target_sec=90)
    srv.select_outline(0)
    srv.write_script()
    srv.generate_audio("n_001")

    r = json.loads(srv.generate_subtitle("n_001"))
    assert r["ok"] and r["artifact_id"] == "subtitle_n_001" and r["version"] == 1
    doc = srv._store().read("subtitle_n_001")
    assert doc["generated_from"] == [{"artifact": "audio_n_001", "version": 1}]  # C-026
    actual = srv._store().read("audio_n_001")["content"]["actual_duration"]
    assert max(s["end"] for s in doc["content"]["segments"]) <= actual  # S-003

    r = json.loads(srv.generate_subtitle("n_001"))  # audio 未变 → 重生成 v2
    assert r["ok"] and r["version"] == 2


def test_generate_subtitle_without_audio_via_tool(tmp_path, monkeypatch):
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    r = json.loads(srv.generate_subtitle("n_001"))
    assert not r["ok"] and "audio 不存在" in r["error"]


def test_evaluate_quality_via_tool(tmp_path, monkeypatch):
    """M2 Commit 5：evaluate_quality 工具 → 快照（observation，含 warnings）。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(srv, "_llm", lambda: None)
    src = tmp_path / "a.md"
    src.write_text("# 主题\n\n正文内容。", encoding="utf-8")
    srv.collect_material(str(src))
    _seed_knowledge(srv)
    srv.propose_outline(target_sec=90)
    srv.select_outline(0)
    srv.write_script()

    r = json.loads(srv.evaluate_quality("script"))
    assert r["ok"] and r["snapshot_id"] == "qs_001"
    assert r["belongs_to"] == {"artifact_id": "script", "artifact_version": 1}
    assert "warning_count" in r and "warnings" in r
    assert (srv._store().root / "quality" / "current.json").exists()


def test_apply_revision_auto_snapshot(tmp_path, monkeypatch):
    """M2-Quality-Layer-Spec Case Q1：apply_revision 后 → QualitySnapshot 自动生成。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(srv, "_llm", lambda: None)
    src = tmp_path / "a.md"
    src.write_text("# 主题\n\n正文内容。", encoding="utf-8")
    srv.collect_material(str(src))
    _seed_knowledge(srv)
    srv.propose_outline(target_sec=90)
    srv.select_outline(0)
    srv.write_script()
    prop = json.loads(srv.propose_revision("n_001", "narration", "更口语化"))

    assert (srv._store().root / "quality" / "current.json").exists() is False  # 尚未有快照
    r = json.loads(srv.apply_revision(prop["proposal_id"]))
    assert r["ok"] and r["version"] == 2
    # 自动生成：快照 belongs_to script v2（observation 不阻断 apply）
    from src.services.quality import quality_view
    view = quality_view(srv._store())
    assert view is not None and view["artifact_version"] == 2


def test_scene_revision_via_tool(tmp_path, monkeypatch):
    """M3 Phase 1：Scene 修订流——候选 → 提案 → apply → scene v+1（R1~R5）。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    monkeypatch.setattr(srv, "_llm", lambda: None)
    store = srv._store()
    store.write("script", {"title": "t", "chapters": [{
        "id": "c1", "title": "c", "purpose": "p", "duration_sec": 30,
        "steps": [{"id": "n_001",
                   "purpose": {"intent": "explain", "key_message": "k"},
                   "narration": "Claude Code 是一个 AI 编程工具",
                   "duration_sec": 8, "visual_hint": "卡片"}]}]})
    p = json.loads(srv.propose_scene("n_001"))
    json.loads(srv.accept_scene(p["proposal_id"]))
    assert store.current_version("scene") == 1

    # 模板模式：候选=原文（R2 单候选 + old/new 对照）
    r = json.loads(srv.propose_scene_revision("n_001", "body", "更直观"))
    assert r["need_user_confirm"] and r["proposal_id"] == "rev_scene_body_n_001"
    assert r["candidate"]["old_value"] == r["candidate"]["new_value"]
    assert r["validation"]["entity_integrity"] == "pass"
    assert "模板模式" in r["warning"]

    r = json.loads(srv.apply_scene_revision(r["proposal_id"]))
    assert r["ok"] and r["version"] == 2  # R3 受控应用：old+1 == new
    # R4：scene v+1 后 preview 重渲染不假失效
    assert store.is_stale("scene") is False
    r = json.loads(srv.render_preview("n_001"))
    assert r["ok"]

    r = json.loads(srv.apply_scene_revision("rev_scene_body_n_001"))  # 重复 apply
    assert not r["ok"] and "已应用" in r["error"]


def test_authority_mapping_complete(tmp_path, monkeypatch):
    """C-037 §6（M3 Phase 4）：AUTHORITY 映射覆盖全部注册工具（无遗漏=无越权盲区）。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    registered = {n for n in dir(srv) if callable(getattr(srv, n))
                  and not n.startswith("_") and n in srv.AUTHORITY}
    assert registered == EXPECTED_TOOLS, f"映射遗漏: {EXPECTED_TOOLS - registered}"
    for t in EXPECTED_TOOLS:
        assert srv.AUTHORITY[t] in ("human", "public")
    assert srv._is_human_only("approve_step") is True
    assert srv._is_human_only("propose_outline") is False


def test_voice_visual_via_tools(tmp_path, monkeypatch):
    """M3 Phase 2：Voice Identity + Visual Direction 提案流（Demo Moment）。"""
    monkeypatch.setattr(srv, "_workspace_dir", str(tmp_path / "ws"))
    store = srv._store()
    store.write("script", {"title": "t", "chapters": [{
        "id": "c1", "title": "c", "purpose": "p", "duration_sec": 30,
        "steps": [{"id": "n_001",
                   "purpose": {"intent": "explain", "key_message": "k"},
                   "narration": "Claude Code 是一个 AI 编程工具",
                   "duration_sec": 8, "visual_hint": "卡片"}]}]})

    r = json.loads(srv.propose_voice_identity())
    assert r["need_user_confirm"] and len(r["candidates"]) == 3
    assert store.read("voice_identity") is None  # 不落盘
    r = json.loads(srv.accept_voice_identity(r["proposal_id"], "zh-CN-YunxiNeural"))
    assert r["ok"] and r["version"] == 1
    assert store.read("voice_identity")["content"]["identity"]["persona"] == "专业讲解"

    r = json.loads(srv.propose_visual_direction())
    assert not r["ok"] and "scene 未确认" in r["error"]  # C-036 锚点拒绝
    store.write("scene", {"type": "statement", "body": []})
    r = json.loads(srv.propose_visual_direction())
    assert r["need_user_confirm"] and len(r["candidates"]) == 4
    r = json.loads(srv.accept_visual_direction(r["proposal_id"], "minimal"))
    assert r["ok"] and r["version"] == 1

    r = json.loads(srv.propose_voice_expression("n_001"))
    assert r["need_user_confirm"]
    r = json.loads(srv.accept_voice_expression(r["proposal_id"], "excited"))
    assert r["ok"] and r["version"] == 2  # identity 资产 v+1（覆盖更新）
    assert store.read("voice_identity")["content"]["expressions"]["n_001"] == {
        "emotion": "excited"}


def _mk_mock_tts():
    from src.services.audio import MockTTS
    return MockTTS()
