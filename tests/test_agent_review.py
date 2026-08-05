"""agent_review 测试 — M8-03 Production Conversational Review（A-037/C-065~067）。

验收映射:
  F1 Conversation 不修改 Artifact（hash unchanged）
  F2 Response 全部引用 Context（related_refs 指向已存在事实）
  F3 Chat history 不成为 Truth（无状态——同一消息独立响应）
  F4 LLM/Agent 输出不能携带 execute/apply（schema 拒绝）
  F5 Action 必须进入已有 Governance（action_request 不执行，
     只给治理入口）
  F6 关闭 session 不影响生产状态（无会话持久化文件）
  F7 Agent 无隐藏 Memory（无 agent_state/conversation_memory 文件）
"""

import hashlib
import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.artifacts import ArtifactStore
from src.modules.agent_review.engine import parse_intent, review
from src.modules.agent_review.models import AgentResponse


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _mk_workspace(ws: Path) -> ArtifactStore:
    store = ArtifactStore(str(ws))
    store.write("audio_manifest", {"chapters": []})
    store.write("timeline", {"tracks": []},
                generated_from=[{"artifact": "audio_manifest", "version": 1}])
    store.write("render_execution", {"chapters": []},
                generated_from=[{"artifact": "timeline", "version": 1}])
    store.write("final_artifact", {"output": {}},
                generated_from=[{"artifact": "timeline", "version": 1},
                                {"artifact": "render_execution", "version": 1}])
    store.write("timeline", {"tracks": []},
                generated_from=[{"artifact": "audio_manifest", "version": 1}])
    return store


# ── F4 schema 边界 ──────────────────────────────────────────────

class TestSchemaBoundary:
    def test_execute_rejected(self):
        with pytest.raises(ValidationError):
            AgentResponse(response_version="0.1", type="explanation",
                          context_ref={}, content="x", execute=True)

    def test_apply_patch_approved_rejected(self):
        with pytest.raises(ValidationError):
            AgentResponse(response_version="0.1", type="action_request",
                          context_ref={}, content="x", apply=True)
        with pytest.raises(ValidationError):
            AgentResponse(response_version="0.1", type="action_request",
                          context_ref={}, content="x", patch={})
        with pytest.raises(ValidationError):
            AgentResponse(response_version="0.1", type="action_request",
                          context_ref={}, content="x", approved=True)

    def test_runtime_command_rejected(self):
        with pytest.raises(ValidationError):
            AgentResponse(response_version="0.1", type="action_request",
                          context_ref={}, content="x",
                          runtime_command="run_render_execution")

    def test_type_enum_frozen(self):
        with pytest.raises(ValidationError):
            AgentResponse(response_version="0.1", type="chat",
                          context_ref={}, content="x")


# ── 意图解析（C-065 ②：Chat Message ≠ Intent）──────────────────

class TestIntentParser:
    def test_explain_intent(self):
        r = parse_intent("为什么最终视频需要重新生成？")
        assert r.request_type == "explanation"
        assert r.subject == "final_artifact"

    def test_action_intent(self):
        r = parse_intent("帮我重新生成一下最终视频")
        assert r.request_type == "action_request"
        assert r.subject == "final_artifact"

    def test_view_intent(self):
        r = parse_intent("当前生产状态怎么样？")
        assert r.request_type == "context_view"


# ── C-086-A Intent Boundary：Mutation 优先路由 + Verb Family ────

class TestIntentMutationPriority:
    """C-086 验收：自然语言修改请求必须进入修改链路（禁止 summary）。"""

    def test_case_a_simplify_natural(self):
        r = parse_intent("第三章讲简单一点")
        assert r.request_type == "modification_request"

    def test_case_b_technical_too_hard(self):
        r = parse_intent("这里太技术化，换个例子")
        assert r.request_type == "modification_request"

    def test_simplify_family(self):
        for m in ("讲简单一点", "讲浅一点", "降低难度", "别这么技术化",
                  "通俗一点", "直白点说"):
            assert parse_intent(m).request_type == "modification_request", m

    def test_replace_family(self):
        for m in ("换个例子", "换个说法", "重新解释一下", "举个例子"):
            assert parse_intent(m).request_type == "modification_request", m

    def test_adjust_family(self):
        for m in ("展开一点", "压缩一点", "删除这部分", "调整一下",
                  "缩短一点"):
            assert parse_intent(m).request_type == "modification_request", m

    def test_query_not_swallowed(self):
        assert parse_intent("当前什么状态？").request_type == "context_view"
        assert parse_intent("为什么需要重新生成？").request_type == "explanation"
        assert parse_intent("帮我重新生成一下最终视频").request_type == "action_request"

    def test_time_fact_still_yields(self):
        # M5 Correction 领域独立链——mutation 让位（C-083 语义保持）
        r = parse_intent("修改字幕时间")
        assert r.request_type == "summary"


# ── F1 Read Only ────────────────────────────────────────────────

class TestF1ReadOnly:
    def test_conversation_does_not_touch_artifacts(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        artifacts = ["timeline.json", "render_execution.json",
                     "final_artifact.json"]
        before = {f: _sha256(ws / f) for f in artifacts}
        review(str(ws), "为什么最终视频需要重新生成？")
        review(str(ws), "重新生成最终视频")
        after = {f: _sha256(ws / f) for f in artifacts}
        assert before == after


# ── F2 Response 全部引用 Context ────────────────────────────────

class TestF2ContextRefs:
    def test_explanation_refs_existing_facts(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        resp = review(str(ws), "为什么最终视频需要重新生成？")
        assert resp["type"] == "explanation"
        assert resp["context_ref"] == {"artifact": "agent_context",
                                       "version": "001"}
        assert len(resp["related_refs"]) >= 1
        for r in resp["related_refs"]:
            assert r["source"] and r["ref"]
        # 引用指向已存在事实（artifact_graph 的 ref 是存在的 artifact）
        for r in resp["related_refs"]:
            if r["source"] == "artifact_graph":
                assert ArtifactStore(str(ws)).read(r["ref"]) is not None


# ── F3 无状态（Chat history 不成为 Truth）───────────────────────

class TestF3Stateless:
    def test_same_message_independent_response(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        r1 = review(str(ws), "为什么最终视频需要重新生成？")
        r2 = review(str(ws), "为什么最终视频需要重新生成？")
        assert r1 == r2  # 无会话状态介入


# ── F5 Action 只进治理 ──────────────────────────────────────────

class TestF5ActionGovernance:
    def test_action_request_does_not_execute(self, tmp_path, monkeypatch):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        from src.modules import script_pipeline as sp
        calls = []
        monkeypatch.setattr(sp.workspace.ScriptWorkspace,
                            "run_final_composition",
                            lambda self: calls.append("run!") or {"ok": True})
        resp = review(str(ws), "重新生成最终视频")
        assert resp["type"] == "action_request"
        assert "Open Regeneration Approval" in resp["content"]
        assert calls == []  # 未执行任何 runtime

    def test_action_request_structure(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        resp = review(str(ws), "重新生成最终视频")
        assert resp["type"] == "action_request"
        assert "M7-04" in resp["content"]  # 治理入口提示
        assert "execute" not in resp


# ── F6/F7 无持久化（session 关闭无影响 / 无隐藏 Memory）──────────

class TestNoPersistence:
    def test_no_session_or_memory_files(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        review(str(ws), "当前生产状态怎么样？")
        review(str(ws), "重新生成最终视频")
        runtime_files = [p.name for p in (ws / "runtime").glob("*")]
        # 无会话/记忆文件（agent_state / conversation_memory）
        assert not any("agent_state" in f or "conversation_memory" in f
                       for f in runtime_files)
        assert not any("conversation" in f or "session" in f
                       for f in runtime_files)
        # 生产状态不受对话影响
        assert ArtifactStore(str(ws)).current_version("final_artifact") == 1


# ── 内容正确性 ──────────────────────────────────────────────────

class TestContent:
    def test_context_view_summary(self, tmp_path):
        ws = tmp_path / "ws"
        _mk_workspace(ws)
        resp = review(str(ws), "当前生产状态怎么样？")
        assert resp["type"] == "context_view"
        assert "final_artifact=stale" in resp["content"] or \
               "final_artifact stale" in resp["content"]
