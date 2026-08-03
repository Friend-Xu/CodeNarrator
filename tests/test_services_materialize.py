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


def test_collect_creates_material_and_knowledge(tmp_path):
    store = _mk(tmp_path)
    r = materialize.collect(_sample(tmp_path), store)
    assert r["ok"] and r["facts"] >= 1
    mat = store.read("material")
    assert mat["version"] == 1 and mat["content"]["title"].startswith("权限模式")
    kn = store.read("knowledge")
    assert kn["generated_from"] == [{"artifact": "material", "version": 1}]
    assert kn["content"]["facts"][0]["source_ref"]  # 源引用必达


def test_missing_source_raises(tmp_path):
    store = _mk(tmp_path)
    try:
        materialize.collect(str(tmp_path / "nope.md"), store)
        assert False, "应抛 FileNotFoundError"
    except FileNotFoundError:
        pass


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
