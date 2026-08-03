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


def test_resolve_material_three_actions(tmp_path):
    store = _mk(tmp_path)
    assert materialize.resolve_material(store, "material/image01", "upload")["status"] == "resolved"
    assert materialize.resolve_material(store, "material/image01", "ai")["status"] == "resolved"
    skip = materialize.resolve_material(store, "material/image01", "skip")
    assert skip["status"] == "open"  # 跳过 = 占位符渲染、请求保持 open（A-001）
    assert "占位符" in skip["note"]
    try:
        materialize.resolve_material(store, "x", "bad")
        assert False
    except ValueError:
        pass
