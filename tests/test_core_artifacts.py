"""core/artifacts.py 单测 — Runtime-State v2.3.1 正式契约。"""

from src.core.artifacts import ArtifactStore


def _mk(tmp_path):
    return ArtifactStore(str(tmp_path / "ws"))


def test_versioned_write(tmp_path):
    store = _mk(tmp_path)
    assert store.write("script", {"steps": []}) == 1
    assert store.write("script", {"steps": []}) == 2
    cur = store.read("script")
    assert cur["version"] == 2 and cur["status"] == "draft"
    assert "_version" not in cur  # C-010：字段无下划线


def test_generated_from_carries_version(tmp_path):
    store = _mk(tmp_path)
    store.write("material", {"title": "m"})
    store.write("script", {"steps": []}, generated_from=[{"artifact": "material", "version": 1}])
    assert store.read("script")["generated_from"] == [{"artifact": "material", "version": 1}]


def test_stale_computed_from_version_diff(tmp_path):
    """改上游 → 下游 stale 由版本差计算得出；无 mark_stale API。"""
    store = _mk(tmp_path)
    store.write("material", {"title": "m"})
    store.write("script", {"steps": []}, generated_from=[{"artifact": "material", "version": 1}])
    assert not store.is_stale("script")
    store.write("material", {"title": "m2"})
    assert store.is_stale("script")
    assert store.stale_edges("script") == [{"artifact": "material", "version": 1}]
    assert not hasattr(store, "mark_stale")


def test_parse_artifact_filename(tmp_path):
    assert ArtifactStore.parse_artifact_filename("audio_n_001_v3.json") == ("audio_n_001", 3)
    assert ArtifactStore.parse_artifact_filename("scene_n_002_v12.json") == ("scene_n_002", 12)
    assert ArtifactStore.parse_artifact_filename("material.json") is None


def test_regeneration_plan_orders_downstream(tmp_path):
    store = _mk(tmp_path)
    store.write("material", {"title": "m"})
    store.write("script", {"steps": []}, generated_from=[{"artifact": "material", "version": 1}])
    store.write("scene", {"type": "statement"}, generated_from=[{"artifact": "script", "version": 1}])
    store.write("preview", {"html": "x"}, generated_from=[{"artifact": "scene", "version": 1}])
    assert store.regeneration_plan("script") == ["scene", "preview"]
    assert "material" not in store.regeneration_plan("script")


def test_stale_view_index_cache(tmp_path):
    store = _mk(tmp_path)
    store.write("material", {"title": "m"})
    store.write("script", {"steps": []}, generated_from=[{"artifact": "material", "version": 1}])
    assert store.stale_view() == []
    store.write("material", {"title": "m2"})
    assert store.stale_view() == ["script"]


def test_approve_keeps_generated_from(tmp_path):
    store = _mk(tmp_path)
    store.write("material", {"title": "m"})
    store.write("script", {"steps": []}, generated_from=[{"artifact": "material", "version": 1}])
    v = store.approve("script")
    assert v == 1  # 版本不变（Runtime-State 4.1：draft → approved 版本不变）
    cur = store.read("script")
    assert cur["status"] == "approved"
    assert cur["generated_from"] == [{"artifact": "material", "version": 1}]
    assert store.read_version("script", 2) is None  # 不产生新版本文件
    assert store.stale_view() == []  # 无假失效


def test_read_version_history(tmp_path):
    store = _mk(tmp_path)
    store.write("script", {"steps": ["a"]})
    store.write("script", {"steps": ["b"]})
    v1 = store.read_version("script", 1)
    assert v1["content"]["steps"] == ["a"]
    assert store.read_version("script", 3) is None


def test_runtime_files_not_artifacts(tmp_path):
    """material_requests.json（运行时实体状态）不计入资产集合。"""
    store = _mk(tmp_path)
    store.write("script", {"steps": []})
    (store.root / "material_requests.json").write_text("[]", encoding="utf-8")
    assert store.all_artifacts() == ["script"]
