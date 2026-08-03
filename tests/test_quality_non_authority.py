"""M2 红线验证 — Quality 是 observation，不是 authority（C-020）。

反向测试：constraint check fail 不得阻塞 Human 决策——
validation fail 的提案被用户接受后照样应用（Human Approval 是唯一裁决）。
"""

from src.core.artifacts import ArtifactStore
from src.services import script
from src.services.proposal import ProposalService

VALIDATION_FAIL = {"entity_integrity": "fail", "numeric_integrity": "fail",
                   "length_check": "fail", "style_check": "warn",
                   "source_constraint": "checked"}


def _mk_script(tmp_path):
    store = ArtifactStore(str(tmp_path / "ws"))
    store.write("script", {
        "title": "t", "chapters": [{
            "id": "c1", "title": "c", "purpose": "p", "duration_sec": 30,
            "steps": [{"id": "n_001",
                       "purpose": {"intent": "explain", "key_message": "k"},
                       "narration": "使用 MCP 协议连接外部工具",
                       "duration_sec": 8, "visual_hint": "卡片"}]}]})
    return store


def test_quality_fail_does_not_block_accept(tmp_path):
    """红线：validation=fail 的提案 → 用户接受 → script v+1（不阻塞）。"""
    store = _mk_script(tmp_path)
    prop = script.propose_revision(store, "n_001", "narration", "新文案",
                                   payload={"old_value": "使用 MCP 协议连接外部工具",
                                            "new_value": "新文案"},
                                   validation=VALIDATION_FAIL)
    ProposalService(str(store.root)).create(prop)

    # 用户仍接受（Human Approval 是唯一裁决，C-020）
    v = script.apply_revision(store, "n_001", "narration", "新文案")
    assert v == 2  # 不被 quality fail 阻塞
    cur = store.read("script")
    assert cur["content"]["chapters"][0]["steps"][0]["narration"] == "新文案"


def test_quality_fail_proposal_carries_fail_state(tmp_path):
    """fail 状态随提案承载（展示），但不出现在资产状态。"""
    store = _mk_script(tmp_path)
    prop = script.propose_revision(store, "n_001", "narration", "x",
                                   validation=VALIDATION_FAIL)
    assert prop["validation"]["entity_integrity"] == "fail"  # 观察数据
    svc = ProposalService(str(store.root))
    svc.create(prop)
    p = svc.get(prop["proposal_id"])
    assert p["status"] == "proposed"  # 提案状态不受 validation 影响


def test_artifact_status_not_derived_from_quality(tmp_path):
    """资产状态（approved/draft）不由 Quality 派生——quality 不进资产外壳。"""
    store = _mk_script(tmp_path)
    store.write("script", {"title": "t", "chapters": []})  # 资产写
    cur = store.read("script")
    assert "quality" not in cur  # 无 quality 字段污染
    assert "checks" not in cur
