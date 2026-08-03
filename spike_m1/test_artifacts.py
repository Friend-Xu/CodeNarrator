"""Artifact Runtime 单测（spike 版）— 验证 Runtime-State v2.3.1 正式契约。

覆盖：版本化写、generated_from 带版本、stale 纯计算（无 mark_stale）、
Regeneration Planner、approve、stale 视图缓存。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from spike_m1.core.artifacts import ArtifactStore


def _mk(tmp_path):
    return ArtifactStore(str(tmp_path / "ws"))


def test_write_increments_version(tmp_path):
    store = _mk(tmp_path)
    assert store.write("script", {"text": "v1"}) == 1
    assert store.write("script", {"text": "v2"}) == 2
    cur = store.read("script")
    assert cur["version"] == 2
    assert cur["status"] == "draft"
    assert "artifact_id" in cur and "updated_at" in cur
    assert "_version" not in cur  # C-010：字段无下划线


def test_generated_from_carries_version(tmp_path):
    store = _mk(tmp_path)
    store.write("material", {"title": "m"})
    store.write("script", {"steps": []}, generated_from=[{"artifact": "material", "version": 1}])
    cur = store.read("script")
    assert cur["generated_from"] == [{"artifact": "material", "version": 1}]


def test_stale_is_computed_not_marked(tmp_path):
    """改上游 → 下游 stale 由版本差计算得出；无 mark_stale API。"""
    store = _mk(tmp_path)
    store.write("material", {"title": "m"})
    store.write("script", {"steps": []}, generated_from=[{"artifact": "material", "version": 1}])
    assert not store.is_stale("script")
    store.write("material", {"title": "m2"})  # material v2
    assert store.is_stale("script")
    assert store.stale_edges("script") == [{"artifact": "material", "version": 1}]
    assert not hasattr(store, "mark_stale")  # 契约：stale 纯计算，不可人工设置


def test_regeneration_plan_orders_downstream(tmp_path):
    store = _mk(tmp_path)
    store.write("material", {"title": "m"})
    store.write("script", {"steps": []}, generated_from=[{"artifact": "material", "version": 1}])
    store.write("scene", {"type": "statement"}, generated_from=[{"artifact": "script", "version": 1}])
    store.write("preview", {"html": "x"}, generated_from=[{"artifact": "scene", "version": 1}])
    plan = store.regeneration_plan("script")
    assert plan == ["scene", "preview"]  # 依赖顺序：先 scene 后 preview
    assert "material" not in plan


def test_approve_sets_status(tmp_path):
    store = _mk(tmp_path)
    store.write("script", {"steps": []})
    store.approve("script")
    assert store.read("script")["status"] == "approved"


def test_stale_view_cache(tmp_path):
    store = _mk(tmp_path)
    store.write("material", {"title": "m"})
    store.write("script", {"steps": []}, generated_from=[{"artifact": "material", "version": 1}])
    assert store.stale_view() == []
    store.write("material", {"title": "m2"})
    assert store.stale_view() == ["script"]  # 读取时计算 + 缓存
    assert (Path(store.root) / ".stale_cache.json").exists()
