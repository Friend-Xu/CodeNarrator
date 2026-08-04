"""services/outline.py + services/script.py 单测 — 大纲提案 + 初稿 + 步级改写循环。"""

import pytest

from src.core.artifacts import ArtifactStore
from src.services import materialize, outline, script

# 素材收集用事实 LLM（2026-08-04 起无 LLM/失败不再产占位事实 → 流程测试需显式事实）
_FACTS_JSON = ('[{"id":"f_001","statement":"六种模式控制 Agent 访问",'
               '"source_ref":"a.md"}]')


def _store_with_outline(tmp_path):
    store = ArtifactStore(str(tmp_path / "ws"))
    p = tmp_path / "a.md"
    p.write_text("# 权限模式\n\n六种模式控制 Agent 访问。", encoding="utf-8")
    materialize.collect(str(p), store, llm=_FakeLLM(_FACTS_JSON))
    from src.services.proposal import ProposalService, accept_outline_proposal
    proposals = outline.propose_outlines(store, target_sec=180)
    svc = ProposalService(str(store.root))
    for pr in proposals:
        svc.create(pr)
    accept_outline_proposal(store, svc, proposals[0]["proposal_id"])
    return store, proposals


def test_propose_three_versions(tmp_path):
    store, proposals = _store_with_outline(tmp_path)
    assert len(proposals) == 3
    assert [p["payload"]["version_label"] for p in proposals] == ["方案 A", "方案 B", "方案 C"]
    assert all(p["type"] == "creation" for p in proposals)
    # 时长守恒：各版总时长 = 目标时长
    for p in proposals:
        assert sum(c["duration_sec"] for c in p["payload"]["outline"]["chapters"]) == 180


def test_select_outline_links_knowledge_version(tmp_path):
    store, _ = _store_with_outline(tmp_path)
    oc = store.read("outline")
    assert oc["generated_from"][0]["artifact"] == "knowledge"
    assert oc["generated_from"][0]["version"] == 1


def test_write_script_from_outline(tmp_path):
    store, _ = _store_with_outline(tmp_path)
    v = script.write_script(store)
    assert v == 1
    sc = store.read("script")
    assert sc["generated_from"] == [{"artifact": "outline", "version": 1}]
    step = sc["content"]["chapters"][0]["steps"][0]
    assert step["id"].startswith("n_") and step["narration"] and step["duration_sec"] > 0


def test_impact_analysis_field_mapping():
    assert script.impact_analysis("n_001", "narration") == ["scene", "audio", "subtitle"]
    assert script.impact_analysis("n_001", "visual_hint") == ["scene"]
    assert script.impact_analysis("n_001", "duration_sec") == ["timeline"]
    with pytest.raises(ValueError):
        script.impact_analysis("n_001", "purpose")  # M1 无意图级修改


def test_propose_then_apply_revision_only_affects_downstream(tmp_path):
    """Revision Cost：单步反馈 → 只重生成该步下游，material/knowledge/outline 不变。"""
    store, _ = _store_with_outline(tmp_path)
    script.write_script(store)
    scene_ver = store.write("scene", {"type": "statement", "body": []},
                            generated_from=[{"artifact": "script", "version": 1}])
    assert scene_ver == 1

    prop = script.propose_revision(store, "n_001", "narration", "更口语化一点")
    assert prop["impact_set"] == ["scene", "audio", "subtitle"]

    script.apply_revision(store, "n_001", "narration", "更口语化一点")
    assert store.current_version("script") == 2
    assert store.is_stale("scene")  # scene 因 script v2 而 stale
    # 无关资产版本全部不变
    for a in ("material", "knowledge", "outline"):
        assert store.current_version(a) == 1, f"{a} 不应被重生成"


def test_revision_unknown_step_rejected(tmp_path):
    store, _ = _store_with_outline(tmp_path)
    script.write_script(store)
    with pytest.raises(KeyError):
        script.apply_revision(store, "n_999", "narration", "x")
    with pytest.raises(ValueError):
        script.apply_revision(store, "n_001", "purpose", "x")


# ── 大纲 LLM 路径（2026-08-04 对齐：真 LLM + 节拍硬验证 + 模板降级）──────────


class _FakeLLM:
    def __init__(self, resp):
        self.resp = resp
        self.calls = 0

    def chat(self, **kw):
        self.calls += 1
        return self.resp


def _valid_outline_json(fact_ids, target_sec):
    half = target_sec // 2
    return ('{"hook": "六种权限模式，多数人只用了三种", '
            '"contrarian": "更多权限不等于更安全", '
            '"chapters": ['
            '{"title": "权限模式是什么", "purpose": "建立认知", "duration_sec": %d, "fact_refs": ["%s"]}, '
            '{"title": "模式怎么选", "purpose": "掌握选择方法", "duration_sec": %d, "fact_refs": ["%s"]}'
            "]}") % (half, fact_ids[0], target_sec - half, fact_ids[0])


def test_llm_outline_generates_with_fact_refs(tmp_path):
    """a 裁决：LLM 生成候选 → hook/反直觉点/章节事实引用；非降级。"""
    store, _ = _store_with_outline(tmp_path)
    fact_ids = [f["id"] for f in store.read("knowledge")["content"]["facts"]]
    llm = _FakeLLM(_valid_outline_json(fact_ids, 180))
    proposals = outline.propose_outlines(store, llm=llm, target_sec=180)
    assert len(proposals) == 3 and llm.calls >= 1
    ok = [p for p in proposals if not p["payload"].get("fallback")]
    assert len(ok) == 3  # 全版 LLM 成功
    payload = ok[0]["payload"]
    assert payload["hook"] and payload["contrarian"]  # 节拍必达
    assert payload["outline"]["chapters"][0]["fact_refs"] == [fact_ids[0]]  # c 溯源
    assert sum(c["duration_sec"] for c in payload["outline"]["chapters"]) == 180


def test_llm_outline_validation_failure_falls_back(tmp_path):
    """约束层级 3+5：LLM 输出违反节拍约束（虚构事实/时长不守恒）→ 重试 → 模板降级。"""
    store, _ = _store_with_outline(tmp_path)
    bad = ('{"hook": "h", "contrarian": "c", "chapters": ['
           '{"title": "t1", "purpose": "p", "duration_sec": 100, "fact_refs": ["f_999"]}]}')
    llm = _FakeLLM(bad)
    proposals = outline.propose_outlines(store, llm=llm, target_sec=180)
    assert all(p["payload"]["fallback"] for p in proposals)  # 校验失败 → 降级标注
    assert llm.calls >= 2  # 重试一次后放弃


def test_llm_outline_excludes_reviewed_facts(tmp_path):
    """B 联动：被排除的事实不再出现在任何候选的 fact_refs 中（LLM 只收到可用事实）。"""
    store = ArtifactStore(str(tmp_path / "ws"))
    p = tmp_path / "a.md"
    p.write_text("# 权限模式\n\n六种模式控制 Agent 访问。", encoding="utf-8")
    facts_llm = _FakeLLM('[{"id":"f_001","statement":"六种权限模式","source_ref":"a.md"},'
                          '{"id":"f_002","statement":"权限边界可配置","source_ref":"a.md"}]')
    materialize.collect(str(p), store, llm=facts_llm)
    materialize.review_knowledge_fact(store, "f_002", excluded=True)
    llm = _FakeLLM(_valid_outline_json(["f_001"], 180))
    proposals = outline.propose_outlines(store, llm=llm, target_sec=180)
    assert all(not pr["payload"].get("fallback") for pr in proposals)
    for pr in proposals:
        for ch in pr["payload"]["outline"]["chapters"]:
            assert "f_002" not in ch["fact_refs"]  # 被排除事实不进大纲依据


def test_propose_single_strategy(tmp_path):
    """2026-08-04 裁决：GUI 选版式 → 只生成对应 1 版（不一次 3 份）。"""
    store = ArtifactStore(str(tmp_path / "ws"))
    p = tmp_path / "a.md"
    p.write_text("# 权限模式\n\n六种模式控制 Agent 访问。", encoding="utf-8")
    materialize.collect(str(p), store, llm=_FakeLLM(_FACTS_JSON))
    proposals = outline.propose_outlines(store, target_sec=180, strategy="按场景")
    assert len(proposals) == 1
    assert proposals[0]["payload"]["strategy"] == "按场景"
    assert sum(c["duration_sec"] for c in proposals[0]["payload"]["outline"]["chapters"]) == 180


def test_propose_unknown_strategy_rejected(tmp_path):
    store = ArtifactStore(str(tmp_path / "ws"))
    p = tmp_path / "a.md"
    p.write_text("# 权限模式\n\n六种模式控制 Agent 访问。", encoding="utf-8")
    materialize.collect(str(p), store, llm=_FakeLLM(_FACTS_JSON))
    with pytest.raises(ValueError, match="未知大纲版式"):
        outline.propose_outlines(store, target_sec=180, strategy="不存在的版式")


def test_apply_outline_persists_hook_and_contrarian(tmp_path):
    """hook/反直觉点进大纲资产（投影补全前提——修复"选定后无法查看"）。"""
    store = ArtifactStore(str(tmp_path / "ws"))
    p = tmp_path / "a.md"
    p.write_text("# 权限模式\n\n六种模式控制 Agent 访问。", encoding="utf-8")
    materialize.collect(str(p), store, llm=_FakeLLM(_FACTS_JSON))
    fact_ids = [f["id"] for f in store.read("knowledge")["content"]["facts"]]
    llm = _FakeLLM(_valid_outline_json(fact_ids, 180))
    proposals = outline.propose_outlines(store, llm=llm, target_sec=180)
    from src.services.proposal import ProposalService, accept_outline_proposal
    svc = ProposalService(str(store.root))
    svc.create(proposals[0])
    accept_outline_proposal(store, svc, proposals[0]["proposal_id"])
    oc = store.read("outline")["content"]
    assert oc["hook"] and oc["contrarian"]  # 资产自包含，投影可直接读
    assert oc["chapters"][0]["purpose"] and oc["chapters"][0]["fact_refs"]


# ── A-009 步计划生成（2026-08-05）：计划先行 → 逐步生成 + 事实溯源落盘 ───────


def _store_with_ascii_outline(tmp_path):
    """含 ASCII 词元的章节（事实检索命中路径：terms 交集需 ASCII 词元）。"""
    store = ArtifactStore(str(tmp_path / "ws"))
    store.write("outline", {"title": "权限模式", "total_duration_sec": 120,
                            "hook": "", "contrarian": "",
                            "chapters": [{"id": "c1", "title": "Permission 模式",
                                          "purpose": "讲解 Permission API",
                                          "duration_sec": 60}]},
                generated_from=[{"artifact": "knowledge", "version": 1}])
    store.write("knowledge", {"facts": [
        {"id": "f_001", "statement": "Permission 模式控制 Agent 访问",
         "source_ref": "a.md", "excluded": False}]},
        generated_from=[{"artifact": "material", "version": 1}])
    return store


def test_script_step_plan_drives_generation(tmp_path):
    """A-009：步计划驱动生成——步数/意图/时长/视觉由计划定，fact_refs 落盘。"""
    class _PlanLLM:
        def __init__(self):
            self.calls = 0

        def chat(self, **kw):
            self.calls += 1
            if self.calls == 1:  # 步计划
                return ('[{"key_message": "对比两种权限模式", "intent": "compare", '
                        '"duration_sec": 12, "visual_hint": "左右对照表", '
                        '"fact_refs": ["f_001"]},'
                        '{"key_message": "如何选择", "intent": "recap", '
                        '"duration_sec": 9, "visual_hint": "决策流程", "fact_refs": []}]')
            return "选择权限模式要看你的工作流。"

    store = _store_with_ascii_outline(tmp_path)
    script.write_script(store, llm=_PlanLLM())
    sc = store.read("script")
    steps = sc["content"]["chapters"][0]["steps"]
    assert len(steps) == 2  # 步数由计划定，非固定 3
    s0 = steps[0]
    assert s0["purpose"]["intent"] == "compare"
    assert s0["purpose"]["key_message"] == "对比两种权限模式"
    assert s0["duration_sec"] == 12
    assert s0["visual_hint"] == "左右对照表"
    assert s0["fact_refs"] == ["f_001"]  # 防编造链：步 → 事实
    assert s0["narration"]  # 逐步生成
    assert steps[1]["purpose"]["intent"] == "recap"


def test_script_plan_retry_then_accepts(tmp_path):
    """A-009 约束体系层级 3：无效计划 → 错误注入重试一次 → 采纳。"""
    class _RetryLLM:
        def __init__(self):
            self.calls = 0

        def chat(self, **kw):
            self.calls += 1
            if self.calls == 1:
                return "不是 JSON"
            return ('[{"key_message": "要点一", "intent": "explain", '
                    '"duration_sec": 10, "visual_hint": "卡", "fact_refs": []},'
                    '{"key_message": "要点二", "intent": "recap", '
                    '"duration_sec": 8, "visual_hint": "流程", "fact_refs": []}]')

    store = _store_with_ascii_outline(tmp_path)
    script.write_script(store, llm=_RetryLLM())
    sc = store.read("script")
    assert len(sc["content"]["chapters"][0]["steps"]) == 2  # 重试成功，非模板 3 步


def test_script_plan_garbage_falls_back_to_template(tmp_path):
    """A-009 层级 5：计划两次失败 → 模板计划（3 步 explain / 8s，旧行为兼容）。"""
    class _GarbageLLM:
        def chat(self, **kw):
            return "我无法完成这个任务"  # 命中防御 marker / 非 JSON

    store = _store_with_ascii_outline(tmp_path)
    script.write_script(store, llm=_GarbageLLM())
    sc = store.read("script")
    steps = sc["content"]["chapters"][0]["steps"]
    assert len(steps) == 3
    assert all(s["purpose"]["intent"] == "explain" for s in steps)
    assert all(s["duration_sec"] == 8 for s in steps)
    assert all(s["fact_refs"] == [] for s in steps)


def test_script_narration_receives_prev_step(tmp_path):
    """A-009 连贯性：逐步生成时前步口播注入下一步 prompt。"""
    class _RecordingLLM:
        def __init__(self):
            self.prompts = []

        def chat(self, **kw):
            self.prompts.append(kw["messages"][0]["content"])
            if len(self.prompts) == 1:  # 步计划（2 步）
                return ('[{"key_message": "要点一", "intent": "explain", '
                        '"duration_sec": 10, "visual_hint": "卡", "fact_refs": []},'
                        '{"key_message": "要点二", "intent": "recap", '
                        '"duration_sec": 8, "visual_hint": "流程", "fact_refs": []}]')
            return "口播文案。"

    llm = _RecordingLLM()
    store = _store_with_ascii_outline(tmp_path)
    script.write_script(store, llm=llm)
    # 调用序：1 次步计划 + 2 次 narration；第 2 步（第 3 次调用）prompt 含前步口播
    assert len(llm.prompts) == 3
    assert "<prev>前一步口播：口播文案。</prev>" in llm.prompts[2]
    assert "<prev>" not in llm.prompts[1]  # 第 1 步无前步

