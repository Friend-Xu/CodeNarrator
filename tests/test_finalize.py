"""services/finalize.py 单测 — Export Hardening（M2 Commit 6）。

验收冻结 Case：E-001 两阶段事务 / E-002 final artifact 注册 / E-003 generated_from
带版本 / E-004 script 修改后 final stale / E-005 export failure 不污染资产状态。
禁止扩展 Render 系统（Queue/Scheduler/Timeline/多格式）。
"""

import pytest

from src.core.artifacts import ArtifactStore
from src.services import audio, finalize, subtitle
from src.services.audio import MockTTS
from src.services.finalize import apply_finalize, dependencies


def _mk_workspace(tmp_path):
    """含 script + scene + audio + subtitle 的最小导出工作区。"""
    store = ArtifactStore(str(tmp_path / "ws"))
    store.write("material", {"title": "权限模式教程"})
    store.write("script", {
        "title": "t", "chapters": [{
            "id": "c1", "title": "c", "purpose": "p", "duration_sec": 30,
            "steps": [{"id": "n_001",
                       "purpose": {"intent": "explain", "key_message": "k"},
                       "narration": "Claude Code 是一个 AI 编程工具",
                       "duration_sec": 8, "visual_hint": "卡片"}]}]})
    store.write("scene", {"type": "statement", "step_id": "n_001",
                          "body": [{"kind": "text", "content": "k"}]})
    audio.generate_audio(store, "n_001", tts=MockTTS())
    subtitle.generate_subtitle(store, "n_001")
    return store


# ── E-001 两阶段事务：propose 不落资产 ──────────────────

def test_e001_propose_does_not_touch_artifacts(tmp_path):
    from src.services.proposal import ProposalService
    store = _mk_workspace(tmp_path)
    svc = ProposalService(str(store.root))
    svc.create({"proposal_id": "finalize_project", "type": "creation",
                "target": {"artifact_id": "final"}, "change_summary": "s",
                "payload": {"title": "t", "dependencies": dependencies(store)}})

    assert store.current_version("final") == 0  # 无 final 资产
    assert "final" not in store.all_artifacts()
    # 现有资产版本不变（只读投影生成提案）
    assert store.current_version("script") == 1
    assert store.current_version("audio_n_001") == 1
    assert store.current_version("subtitle_n_001") == 1
    assert store.current_version("scene") == 1


# ── E-002 final artifact 注册 ───────────────────────────

def test_e002_apply_creates_final_artifact(tmp_path):
    store = _mk_workspace(tmp_path)
    r = apply_finalize(store)
    assert r["ok"] and r["artifact_id"] == "final" and r["version"] == 1

    doc = store.read("final")
    assert doc["status"] == "approved"  # apply 即 Human 确认
    assert doc["content"]["path"] == "final/final_v1.json"
    assert (store.root / "final" / "final_v1.json").exists()  # 版本化 manifest
    assert doc["content"]["dependencies"]  # 锁定资产版本清单


# ── E-003 generated_from 带版本 ─────────────────────────

def test_e003_final_generated_from_has_versions(tmp_path):
    store = _mk_workspace(tmp_path)
    apply_finalize(store)
    doc = store.read("final")
    g = {e["artifact"]: e["version"] for e in doc["generated_from"]}
    assert g["scene"] == 1
    assert g["audio_n_001"] == 1
    assert g["subtitle_n_001"] == 1
    assert all(isinstance(v, int) for v in g.values())


# ── E-004 script 修改后 final stale ─────────────────────

def test_e004_script_change_stales_final(tmp_path):
    """单跳语义（C-010）：final 依赖 audio 版本——script 变更 → audio 重生成 → final stale。

    不偷懒 invalidate_everything：script v2 时 final 边 {audio,1} 仍匹配当前 v1
    （不直接 stale）；audio 重生成 v2 后版本差驱动 final stale。
    """
    store = _mk_workspace(tmp_path)
    apply_finalize(store)
    assert store.is_stale("final") is False

    from src.services import script
    script.apply_revision(store, "n_001", "narration", "改后的文案")  # script v2
    assert store.is_stale("audio_n_001") is True
    assert store.is_stale("subtitle_n_001") is False  # 单跳：subtitle 只看 audio 边
    assert store.is_stale("final") is False  # audio 版本未变，final 边仍匹配

    audio.generate_audio(store, "n_001", tts=MockTTS())  # audio v2（重生成）
    assert store.is_stale("final") is True  # 依赖边 audio v1 ≠ v2 → 需重导出

    subtitle.generate_subtitle(store, "n_001")  # subtitle v2
    r = apply_finalize(store)  # 重导出
    assert r["version"] == 2 and store.is_stale("final") is False


# ── E-005 export failure 不污染资产状态 ─────────────────

def test_e005_failure_no_pollution(tmp_path):
    store = ArtifactStore(str(tmp_path / "ws"))
    store.write("material", {"title": "t"})
    # 无 scene → apply 失败：无 final 资产、无 failed 状态
    with pytest.raises(RuntimeError, match="scene 不存在"):
        apply_finalize(store)
    assert store.read("final") is None
    assert "final" not in store.all_artifacts()
    # 资产状态集合只有 draft|approved（M1 三层状态模型不被污染）
    statuses = {doc["status"] for a in store.all_artifacts()
                if (doc := store.read(a))}
    assert statuses <= {"draft", "approved"}


# ── 边界：提案校验 ──────────────────────────────────────

def test_apply_without_proposal_rejected(tmp_path):
    from src.services.proposal import ProposalService
    store = _mk_workspace(tmp_path)
    svc = ProposalService(str(store.root))
    with pytest.raises(KeyError, match="未知提案"):
        apply_finalize_via_svc(store, svc, "nonexistent")


def test_apply_twice_rejected(tmp_path):
    from src.services.proposal import ProposalService
    store = _mk_workspace(tmp_path)
    svc = ProposalService(str(store.root))
    pid = svc.create({"proposal_id": "finalize_project", "type": "creation",
                      "target": {"artifact_id": "final"}, "change_summary": "s"})
    apply_finalize_via_svc(store, svc, pid)
    with pytest.raises(ValueError, match="已应用"):
        apply_finalize_via_svc(store, svc, pid)


def apply_finalize_via_svc(store, svc, proposal_id):
    """模拟 mcp 工具顺序：校验提案 → 领域 apply → transition。"""
    prop = svc.get(proposal_id)
    if prop["status"] == "accepted":
        raise ValueError(f"提案已应用: {proposal_id}")
    r = apply_finalize(store)
    svc.transition(proposal_id, "accepted")
    return r
