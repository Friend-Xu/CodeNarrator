"""services/materialize.py 单测 — 素材收集 + AssetRequirement + MaterialRequest。"""

from src.core.artifacts import ArtifactStore
from src.services import materialize


def _mk(tmp_path):
    return ArtifactStore(str(tmp_path / "ws"))


def _sample(tmp_path):
    p = tmp_path / "article.md"
    p.write_text("# 权限模式\n\nClaude Code 提供六种权限模式，控制 Agent 访问。",
                 encoding="utf-8")
    return str(p)


class _FakeLLM:
    """模拟 LLM：返回固定事实表（需要真实事实的测试用）；fail=True → 提取抛错。

    2026-08-04 起无 LLM/失败不再产占位事实 → 断言事实的测试必须显式给 llm。
    """

    def __init__(self, facts=None, fail=False):
        self._facts = facts or [
            {"id": "f_001", "statement": "权限模式有六种模式", "source_ref": "§1"},
            {"id": "f_002", "statement": "Agent 访问受权限控制", "source_ref": "§2"},
        ]
        self._fail = fail

    def chat(self, *, messages, system, max_tokens=4096):
        import json
        if self._fail:
            raise RuntimeError("LLM 服务不可用")
        return json.dumps(self._facts, ensure_ascii=False)


def test_collect_creates_material_and_knowledge(tmp_path):
    store = _mk(tmp_path)
    r = materialize.collect(_sample(tmp_path), store, llm=_FakeLLM())
    assert r["ok"] and r["facts"] >= 1
    mat = store.read("material")
    assert mat["version"] == 1
    assert mat["content"]["materials"][0]["title"].startswith("权限模式")  # 池结构
    assert mat["content"]["materials"][0]["extraction"] == "done"  # 提取成功 → done
    assert mat["content"]["materials"][0]["head"]  # head 快照落盘（重试用）
    assert mat["version"] == 1  # 状态写经 update_content，不 bump 版本（C-036 稳定）
    kn = store.read("knowledge")
    assert kn["generated_from"] == [{"artifact": "material", "version": 1}]
    assert kn["content"]["facts"][0]["source_ref"]  # 源引用必达


def test_collect_pool_appends_not_overwrites(tmp_path):
    """池裁决：第二次收集 → 追加进 materials（旧素材保留），material 版本 +1。"""
    store = _mk(tmp_path)
    p1 = tmp_path / "a.md"
    p1.write_text("# 权限模式\n\n六种模式说明。", encoding="utf-8")
    p2 = tmp_path / "b.md"
    p2.write_text("# 权限模式进阶\n\n高阶用法与限制。", encoding="utf-8")
    r1 = materialize.collect(str(p1), store, llm=_FakeLLM())
    r2 = materialize.collect(str(p2), store, llm=_FakeLLM())
    assert r2["ok"]
    mat = store.read("material")
    assert mat["version"] == 2  # 池内追加 → 版本 +1（下游 stale 触发）
    pool = mat["content"]["materials"]
    assert [m["title"] for m in pool] == ["权限模式", "权限模式进阶"]  # 旧素材保留
    assert [m["id"] for m in pool] == ["mat_001", "mat_002"]
    # 知识合并：两条素材的事实都在，且去重后按池编号接续
    kn = store.read("knowledge")
    assert len(kn["content"]["facts"]) >= 2
    assert kn["generated_from"] == [{"artifact": "material", "version": 2}]
    assert kn["content"]["facts"][0]["id"] == "f_001"
    assert kn["content"]["facts"][1]["id"] == "f_002"


def test_collect_knowledge_merge_dedup(tmp_path):
    """知识合并：同 statement 事实不重复收录（防重复收集污染知识表）。"""
    store = _mk(tmp_path)
    text = "# 权限模式\n\n六种模式说明。"
    p1 = tmp_path / "a.md"
    p1.write_text(text, encoding="utf-8")
    p2 = tmp_path / "b.md"
    p2.write_text(text, encoding="utf-8")  # 相同内容
    materialize.collect(str(p1), store, llm=_FakeLLM())
    n1 = len(store.read("knowledge")["content"]["facts"])
    materialize.collect(str(p2), store, llm=_FakeLLM())
    n2 = len(store.read("knowledge")["content"]["facts"])
    assert n1 == n2  # 相同素材重复收集 → 事实不翻倍


def test_review_knowledge_fact_exclude_and_restore(tmp_path):
    """B 轻量审阅：排除事实 → 落盘 excluded_ids + 知识版本 +1；可恢复。"""
    store = _mk(tmp_path)
    materialize.collect(_sample(tmp_path), store, llm=_FakeLLM())
    fact_id = store.read("knowledge")["content"]["facts"][0]["id"]
    r = materialize.review_knowledge_fact(store, fact_id, excluded=True)
    assert r["excluded"] is True
    kn = store.read("knowledge")
    assert fact_id in kn["content"]["excluded_ids"]
    assert kn["version"] == 2  # 排除 → 版本 +1（大纲需重做）
    # 恢复
    materialize.review_knowledge_fact(store, fact_id, excluded=False)
    kn = store.read("knowledge")
    assert fact_id not in kn["content"]["excluded_ids"]
    # 未知事实拒绝
    try:
        materialize.review_knowledge_fact(store, "f_999", excluded=True)
        assert False, "应抛 KeyError"
    except KeyError:
        pass


def test_collect_binds_facts_to_material(tmp_path):
    """删除前提：事实绑定 material_id（素材 → 其事实 精确清除）。"""
    store = _mk(tmp_path)
    materialize.collect(_sample(tmp_path), store, llm=_FakeLLM())
    kn = store.read("knowledge")
    assert all(f["material_id"] == "mat_001" for f in kn["content"]["facts"])


def test_collect_backfills_id_for_legacy_material(tmp_path):
    """旧单文档（id=None）在下一次收集时自动补 id（删除可定位）。"""
    store = _mk(tmp_path)
    store.write("material", {"title": "旧文档", "source": "old.md", "source_type": "file"})
    materialize.collect(_sample(tmp_path), store)
    pool = store.read("material")["content"]["materials"]
    assert pool[0]["id"] == "mat_001"  # 旧条目补 id
    assert pool[1]["id"] == "mat_002"


def test_remove_material_fresh(tmp_path):
    """情况 1：素材事实未被大纲引用 → fresh，轻量后果。"""
    store = _mk(tmp_path)
    materialize.collect(_sample(tmp_path), store,
                        llm=_FakeLLM(facts=[{"id": "f_001", "statement": "唯一事实",
                                             "source_ref": "§1"}]))
    r = materialize.remove_material(store, "mat_001")
    assert r["impact"] == "fresh" and r["removed_facts"] == 1
    assert store.read("material")["content"]["materials"] == []  # 空池合法
    assert store.read("knowledge")["content"]["facts"] == []  # 其事实已清除


def test_remove_material_chained(tmp_path):
    """情况 2：素材事实已被大纲引用 → chained + referenced_by 章节。"""
    store = _mk(tmp_path)
    materialize.collect(_sample(tmp_path), store, llm=_FakeLLM())
    fact_id = store.read("knowledge")["content"]["facts"][0]["id"]
    store.write("outline", {"title": "t", "total_duration_sec": 60,
                            "chapters": [{"id": "c1", "title": "基础", "purpose": "p",
                                          "duration_sec": 60, "fact_refs": [fact_id]}]},
                generated_from=[{"artifact": "knowledge", "version": 1}])
    r = materialize.remove_material(store, "mat_001")
    assert r["impact"] == "chained"
    assert r["referenced_by"] == ["基础"]
    assert store.read("outline") is not None  # outline 资产不动，仅因版本差变 stale
    assert store.is_stale("outline")  # 知识版本 +1 → 大纲需重做


def test_remove_material_cleans_excluded_and_unknown(tmp_path):
    """删除同时清理排除记录；未知素材拒绝；仅删目标素材不影响其他。"""
    store = _mk(tmp_path)
    p1 = tmp_path / "a.md"
    p1.write_text("# A\n\naa", encoding="utf-8")
    p2 = tmp_path / "b.md"
    p2.write_text("# B\n\nbb", encoding="utf-8")
    materialize.collect(str(p1), store, llm=_FakeLLM())
    materialize.collect(str(p2), store, llm=_FakeLLM())
    facts = store.read("knowledge")["content"]["facts"]
    victim = [f for f in facts if f["material_id"] == "mat_001"][0]
    materialize.review_knowledge_fact(store, victim["id"], excluded=True)
    r = materialize.remove_material(store, "mat_001")
    kn = store.read("knowledge")
    assert victim["id"] not in kn["content"]["excluded_ids"]  # 排除记录清理
    assert all(f["material_id"] == "mat_002" for f in kn["content"]["facts"])  # 其他素材事实保留
    try:
        materialize.remove_material(store, "mat_999")
        assert False, "应抛 KeyError"
    except KeyError:
        pass


def test_missing_source_raises(tmp_path):
    store = _mk(tmp_path)
    try:
        materialize.collect(str(tmp_path / "nope.md"), store)
        assert False, "应抛 FileNotFoundError"
    except FileNotFoundError:
        pass


def test_collect_source_reference_provenance(tmp_path):
    """C-038：source_reference 写入 Material.source，本地路径不进 Artifact。"""
    store = _mk(tmp_path)
    r = materialize.collect(_sample(tmp_path), store, source_reference="https://example.com/a.md",
                            source_type="url")
    assert r["ok"]
    mat = store.read("material")
    assert mat["content"]["materials"][0]["source"] == "https://example.com/a.md"  # provenance 非本地路径
    assert mat["content"]["materials"][0]["source_type"] == "url"
    assert "tmp" not in mat["content"]["materials"][0]["source"]  # 工程路径不泄漏
    assert mat["content"]["materials"][0]["collected_at"]  # C-038 source metadata


def test_collect_from_url_injected(tmp_path):
    """C-038 B1：URL 收集 → source=url；临时区清理；github → clone 语义。"""
    store = _mk(tmp_path)
    src = tmp_path / "repo"
    src.mkdir()
    (src / "README.md").write_text("# 权限模式\n\n六种模式说明。", encoding="utf-8")

    def fake_fetch(url, dest_dir):
        target = dest_dir / "repo"
        import shutil
        shutil.copytree(src, target)
        return target, "github"

    r = materialize.collect_from_url("https://github.com/friend/repo", store,
                                     llm=_FakeLLM(), _fetch=fake_fetch)
    assert r["ok"]
    mat = store.read("material")
    assert mat["content"]["materials"][0]["source"] == "https://github.com/friend/repo"
    assert mat["content"]["materials"][0]["source_type"] == "github"
    assert not (store.root / "assets" / "imports" / "repo").exists()  # 临时区已清理
    kn = store.read("knowledge")
    assert kn["generated_from"] == [{"artifact": "material", "version": 1}]


def test_collect_from_url_failure_no_asset(tmp_path):
    """C-038：收集失败 → 不落资产（E-005 语义延续）。"""
    store = _mk(tmp_path)

    def boom(url, dest_dir):
        raise ValueError("无法访问该地址（网络不可达或超时）")

    try:
        materialize.collect_from_url("https://example.com/x.md", store, _fetch=boom)
        assert False, "应抛 ValueError"
    except ValueError:
        pass
    assert store.read("material") is None and store.read("knowledge") is None


def test_asset_requirements_empty_without_scene(tmp_path):
    store = _mk(tmp_path)
    assert materialize.asset_requirements(store) == []


def test_asset_requirements_aggregate_references(tmp_path):
    store = _mk(tmp_path)
    store.write("scene", {"type": "statement", "step_id": "n_001",
                          "body": [{"kind": "reference", "source": "material/image01",
                                    "content": "设置页面截图"}]})
    reqs = materialize.asset_requirements(store)
    assert reqs == [{"asset_id": "material/image01",
                     "description": "设置页面截图", "status": "requested",
                     "referenced_by": ["n_001"]}]


def _scene_with_ref(store, asset="material/image01"):
    store.write("scene", {"type": "statement", "step_id": "n_001",
                          "body": [{"kind": "reference", "source": asset,
                                    "content": "设置页面截图"}]})


def _scene_with_refs(store, assets=("material/image01", "material/image02")):
    store.write("scene", {"type": "statement", "step_id": "n_001",
                          "body": [{"kind": "reference", "source": a,
                                    "content": "设置页面截图"} for a in assets]})


def test_material_requests_derived_open_readonly(tmp_path):
    store = _mk(tmp_path)
    _scene_with_ref(store)
    reqs = materialize.material_requests(store)
    assert len(reqs) == 1
    r = reqs[0]
    assert r["request_id"] == "mr_material/image01"
    assert r["target"] == {"artifact_id": "script", "step_id": "n_001"}
    assert r["type"] == "visual_reference"
    assert r["status"] == "open"  # 未响应 → 派生默认 open
    # 投影只读：不写盘（runtime entity 归 session/，不进资产根）
    assert not (store.root / "session" / "material_requests.json").exists()


def test_resolve_three_actions_persisted(tmp_path):
    store = _mk(tmp_path)
    _scene_with_refs(store)

    r = materialize.resolve_material_request(store, "mr_material/image01", "upload",
                                             note="assets/a.png")
    assert r["status"] == "resolved"
    r = materialize.resolve_material_request(store, "mr_material/image01", "reference",
                                             note="类似工业机械臂结构图")
    assert r["status"] == "resolved"  # 状态可再转移
    r = materialize.resolve_material_request(store, "mr_material/image02", "skip",
                                             note="占位符渲染")
    assert r["status"] == "skipped"  # skip 显式标记缺口不补（防重复提出）

    # 刷新后状态保持（P1 Case 2）——落盘于 session/（§6.1 runtime entity 归位）
    reqs = {x["request_id"]: x for x in materialize.material_requests(store)}
    assert reqs["mr_material/image01"]["status"] == "resolved"
    assert reqs["mr_material/image01"]["annotation"] == "类似工业机械臂结构图"
    assert reqs["mr_material/image02"]["status"] == "skipped"
    assert (store.root / "session" / "material_requests.json").exists()

    try:
        materialize.resolve_material_request(store, "mr_material/image01", "bad")
        assert False
    except ValueError:
        pass
    try:
        materialize.resolve_material_request(store, "mr_unknown", "skip")
        assert False
    except KeyError:
        pass


def test_upload_material_copies_file(tmp_path):
    store = _mk(tmp_path)
    _scene_with_ref(store)
    src = tmp_path / "shot.png"
    src.write_bytes(b"png-data")
    r = materialize.upload_material(store, "mr_material/image01", str(src))
    assert r["status"] == "resolved"
    target = store.root / "assets" / "mr_material_image01_shot.png"  # "/" 已消毒
    assert target.exists() and target.read_bytes() == b"png-data"


# ── 知识提取状态（2026-08-04 裁决：失败不写占位事实，显式 failed + 可重试）──

def test_extract_failure_marks_failed_no_placeholder(tmp_path):
    """LLM 失败（重试 2 次后）→ 素材 failed + 原因；**不写占位事实**、知识不产生。"""
    store = _mk(tmp_path)
    r = materialize.collect(_sample(tmp_path), store, llm=_FakeLLM(fail=True))
    assert r["ok"] and r["facts"] == 0  # 收集成功，但零事实
    mat = store.read("material")
    assert mat["content"]["materials"][0]["extraction"] == "failed"
    assert mat["content"]["materials"][0]["extraction_error"]  # 原因可见（空内容/未配置等）
    assert store.read("knowledge") is None  # 失败不产知识资产（无占位事实）


def test_no_llm_marks_failed(tmp_path):
    """未配置 LLM（模板/E2E 模式）→ failed + 原因可见，而非假"已收录"事实。"""
    store = _mk(tmp_path)
    materialize.collect(_sample(tmp_path), store)  # llm=None
    mat = store.read("material")
    assert mat["content"]["materials"][0]["extraction"] == "failed"
    assert "LLM" in mat["content"]["materials"][0]["extraction_error"]
    assert store.read("knowledge") is None


def test_retry_extraction_recovers(tmp_path):
    """失败 → retry_extraction（读回 head 快照，无需重新上传）→ done + 事实出现。"""
    store = _mk(tmp_path)
    materialize.collect(_sample(tmp_path), store, llm=_FakeLLM(fail=True))
    assert store.read("knowledge") is None

    added = materialize.retry_extraction(store, "mat_001", llm=_FakeLLM())
    assert added >= 1
    kn = store.read("knowledge")
    assert kn["content"]["facts"][0]["material_id"] == "mat_001"
    mat = store.read("material")
    assert mat["content"]["materials"][0]["extraction"] == "done"
    assert mat["version"] == 1  # 状态写不 bump 版本


def test_retry_unknown_material_raises(tmp_path):
    store = _mk(tmp_path)
    try:
        materialize.retry_extraction(store, "mat_999", llm=_FakeLLM())
        assert False, "应抛 KeyError"
    except KeyError:
        pass
