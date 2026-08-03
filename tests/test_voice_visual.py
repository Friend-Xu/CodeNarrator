"""M3 Phase 2 验收 — Voice / Visual Proposal（Demo Moment：人可见的创作选择）。

C-031：Voice Identity=Project 级 / Voice Expression=Unit 覆盖（继承+异常）；
Visual Direction 依赖 confirmed Scene（C-036 RC-2 锚点校验）。
C-030：decision_origin="human" 进提案（accept 即 Human 决策）。
"""

import pytest

from src.core.artifacts import ArtifactStore
from src.services import voice, visual
from src.services.audio import generate_audio


def _mk_workspace(tmp_path):
    store = ArtifactStore(str(tmp_path / "ws"))
    store.write("script", {"title": "t", "chapters": [{
        "id": "c1", "title": "c", "purpose": "p", "duration_sec": 30,
        "steps": [{"id": "n_001",
                   "purpose": {"intent": "explain", "key_message": "k"},
                   "narration": "Claude Code 是一个 AI 编程工具",
                   "duration_sec": 8, "visual_hint": "卡片"}]}]})
    return store


# ── Voice Identity ───────────────────────────────────────

def test_voice_identity_propose_readonly(tmp_path):
    store = _mk_workspace(tmp_path)
    cands = voice.propose_voice_identity(store)
    assert len(cands) == 3
    assert all("voice_id" in c and "persona" in c for c in cands)
    assert store.read("voice_identity") is None  # 不落盘


def test_voice_identity_apply(tmp_path):
    store = _mk_workspace(tmp_path)
    v = voice.apply_voice_identity(store, "zh-CN-YunxiNeural")
    assert v == 1
    content = store.read("voice_identity")["content"]
    assert content["identity"]["voice_id"] == "zh-CN-YunxiNeural"
    assert content["identity"]["persona"] == "专业讲解"


def test_voice_identity_unknown_rejected(tmp_path):
    store = _mk_workspace(tmp_path)
    with pytest.raises(ValueError, match="未知 voice"):
        voice.apply_voice_identity(store, "no-such-voice")


def test_voice_expression_unit_override(tmp_path):
    """继承 + 覆盖：identity 确认后，Unit 情绪覆盖更新 expressions（资产 v+1）。"""
    store = _mk_workspace(tmp_path)
    voice.apply_voice_identity(store, "zh-CN-XiaoxiaoNeural")
    v = voice.apply_voice_expression(store, "n_001", "excited")
    assert v == 2  # identity 资产 v+1
    content = store.read("voice_identity")["content"]
    assert content["expressions"]["n_001"] == {"emotion": "excited"}
    assert content["identity"]["voice_id"] == "zh-CN-XiaoxiaoNeural"  # 身份保留


def test_voice_expression_requires_identity(tmp_path):
    store = _mk_workspace(tmp_path)
    with pytest.raises(RuntimeError, match="voice_identity 未确认"):
        voice.propose_voice_expression(store, "n_001")


def test_generate_audio_uses_voice_identity(tmp_path):
    """generate_audio 消费 voice_identity（Human 选择的身份生效）。"""
    store = _mk_workspace(tmp_path)
    assert voice.voice_id_for(store) == "zh-CN-XiaoxiaoNeural"  # 默认
    voice.apply_voice_identity(store, "zh-CN-YunxiNeural")
    r = generate_audio(store, "n_001")  # tts=None → MockTTS(voice=voice_id_for)
    doc = store.read("audio_n_001")
    assert doc["content"]["voice_id"] == "zh-CN-YunxiNeural"  # 身份已切换


# ── Visual Direction ─────────────────────────────────────

def test_visual_propose_requires_confirmed_scene(tmp_path):
    """C-036 RC-2：scene 未确认 → 拒绝（unconfirmed_dependency 语义）。"""
    store = _mk_workspace(tmp_path)
    with pytest.raises(RuntimeError, match="scene 未确认"):
        visual.propose_visual_direction(store)


def test_visual_propose_after_scene(tmp_path):
    store = _mk_workspace(tmp_path)
    store.write("scene", {"type": "statement", "body": []})
    cands = visual.propose_visual_direction(store)
    assert len(cands) == 4
    assert store.read("visual_direction") is None  # 不落盘


def test_visual_apply(tmp_path):
    store = _mk_workspace(tmp_path)
    v = visual.apply_visual_direction(store, "minimal")
    assert v == 1
    content = store.read("visual_direction")["content"]
    assert content["style"] == "minimal"
    assert "desc" in content


# ── decision_origin（C-030）─────────────────────────────

def test_proposal_carries_decision_origin(tmp_path):
    """Phase 2 提案承载 decision_origin=human（C-030 轻量落地）。"""
    from src.services.proposal import ProposalService
    store = _mk_workspace(tmp_path)
    store.write("scene", {"type": "statement", "body": []})
    svc = ProposalService(str(store.root))
    svc.create({"proposal_id": "cr_visual_direction", "type": "creation",
                "target": {"artifact_id": "visual_direction"},
                "decision_origin": "human",
                "payload": {"candidates": visual.STYLE_CATALOG}})
    p = svc.get("cr_visual_direction")
    assert p["decision_origin"] == "human"
    assert p["status"] == "proposed"
