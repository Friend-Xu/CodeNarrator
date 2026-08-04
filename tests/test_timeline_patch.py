"""timeline_patch.py 测试 — M5-02 Patch Model（A-021/C-049）契约测试。

验收映射：
  A. subtitle_shift 只平移（start/end 同 delta），长度变更被拒
  B. scene_duration_adjustment 载荷 start 不变 / end += delta；
     无 duration 字段（TimelineItem 以 [start,end) 承载）
  C. patch 落盘含 before/after + decision_origin；回滚 = 反向 patch
  D. scope 冻结 chapter（global 被拒）；created_from 含 source +
     timeline_version（版本锚点）
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.models.timeline_patch import (
    PatchProvenance,
    PatchTarget,
    PatchWindow,
    TimelinePatch,
)
from src.services.timeline_patch import inverse, list_patches, load_patch, save_patch


def make_patch(**kw) -> TimelinePatch:
    base = dict(
        patch_type="subtitle_shift",
        target=PatchTarget(track="subtitle", item_ref="script/ch_01/n_003"),
        delta_sec=0.8,
        before=PatchWindow(start=12.3, end=15.8),
        after=PatchWindow(start=13.1, end=16.6),
        created_from=PatchProvenance(source="correction_review", timeline_version=1),
    )
    base.update(kw)
    return TimelinePatch(**base)


# ── 验收 A：subtitle_shift 纯平移 ─────────────────────────────

def test_shift_valid():
    p = make_patch()
    assert p.scope == "chapter" and p.decision_origin == "human"
    assert p.target.item_ref == "script/ch_01/n_003"  # TimelineItem.ref 原样
    assert (p.after.end - p.after.start) == pytest.approx(p.before.end - p.before.start)


def test_shift_rejects_length_change():
    with pytest.raises(ValueError, match="after.end 必须"):
        make_patch(after=PatchWindow(start=13.1, end=17.0))  # end 多移 0.5 → 长度变化


def test_shift_rejects_delta_inconsistency():
    with pytest.raises(ValueError, match="delta_sec"):
        make_patch(delta_sec=0.5)  # delta 与 after 不一致


def test_shift_rejects_scene_track():
    with pytest.raises(ValueError, match="subtitle 轨道"):
        make_patch(target=PatchTarget(track="scene", item_ref="scene_ch_01_s01"))


# ── 验收 B：scene_duration_adjustment 时长变化 ────────────────

def test_scene_duration_valid():
    p = make_patch(patch_type="scene_duration_adjustment",
                   target=PatchTarget(track="scene", item_ref="scene_ch_01_s01"),
                   delta_sec=2.0,
                   before=PatchWindow(start=10.0, end=18.0),
                   after=PatchWindow(start=10.0, end=20.0))
    assert (p.after.end - p.after.start) - (p.before.end - p.before.start) \
        == pytest.approx(2.0)


def test_scene_duration_rejects_start_move():
    with pytest.raises(ValueError, match="start 不变"):
        make_patch(patch_type="scene_duration_adjustment",
                   target=PatchTarget(track="scene", item_ref="scene_ch_01_s01"),
                   delta_sec=2.0,
                   before=PatchWindow(start=10.0, end=18.0),
                   after=PatchWindow(start=11.0, end=20.0))


def test_scene_duration_rejects_zero_delta():
    with pytest.raises(ValueError, match="不能为 0"):
        make_patch(patch_type="scene_duration_adjustment",
                   target=PatchTarget(track="scene", item_ref="scene_ch_01_s01"),
                   delta_sec=0.0,
                   before=PatchWindow(start=10.0, end=18.0),
                   after=PatchWindow(start=10.0, end=18.0))


def test_window_no_duration_field():
    """TimelineItem 无 duration 字段——patch 载荷同形（[start,end) 承载）。"""
    with pytest.raises(ValueError):
        make_patch(after={"start": 10.0, "end": 20.0, "duration": 10.0})


# ── R-T03：audio_boundary_alignment（Audio immutable；start 对齐）──────

def test_alignment_valid():
    p = make_patch(patch_type="audio_boundary_alignment",
                   target=PatchTarget(track="scene", item_ref="scene_ch_01_s01"),
                   delta_sec=0.5,
                   before=PatchWindow(start=10.0, end=18.0),
                   after=PatchWindow(start=10.5, end=18.0))  # start 对齐，end 不动
    assert p.after.end == p.before.end


def test_alignment_rejects_end_move():
    with pytest.raises(ValueError, match="end 不动"):
        make_patch(patch_type="audio_boundary_alignment",
                   target=PatchTarget(track="scene", item_ref="scene_ch_01_s01"),
                   delta_sec=0.5,
                   before=PatchWindow(start=10.0, end=18.0),
                   after=PatchWindow(start=10.5, end=18.5))


def test_alignment_rejects_audio_track():
    # Audio immutable 由 PatchTarget.track 的 Literal 结构性排除
    # （'audio' 根本进不了 target，比 validator 更早生效）
    with pytest.raises(ValueError):
        make_patch(patch_type="audio_boundary_alignment",
                   target=PatchTarget(track="audio", item_ref="audio_manifest"),
                   delta_sec=0.3,
                   before=PatchWindow(start=0.0, end=18.0),
                   after=PatchWindow(start=0.3, end=18.3))


# ── 验收 D：scope / provenance 冻结 ───────────────────────────

def test_scope_frozen_chapter():
    with pytest.raises(ValueError):
        make_patch(scope="global")
    with pytest.raises(ValueError):
        make_patch(decision_origin="system_default")


def test_provenance_fields():
    p = make_patch()
    assert p.created_from.source == "correction_review"
    assert p.created_from.timeline_version == 1  # 版本锚点（patch 基于 timeline v1）


def test_unknown_field_rejected():
    with pytest.raises(ValueError):
        TimelinePatch.model_validate({**make_patch().model_dump(), "confidence": 0.9})


def test_window_illegal_order():
    with pytest.raises(ValueError, match="窗口非法"):
        make_patch(before=PatchWindow(start=15.0, end=12.0))


# ── 验收 C：落盘 + 回滚 = 反向 patch ──────────────────────────

def test_save_load_roundtrip(tmp_path):
    p = make_patch()
    pid = save_patch(str(tmp_path), p)
    assert pid == "patch_001"
    loaded = load_patch(str(tmp_path), pid)
    assert loaded == p.model_copy(update={"patch_id": pid})
    assert (tmp_path / "timeline" / "patches" / "patch_001.json").exists()
    doc = json.loads((tmp_path / "timeline" / "patches" / "patch_001.json")
                     .read_text(encoding="utf-8"))
    assert doc["before"]["start"] == 12.3 and doc["after"]["end"] == 16.6
    assert doc["decision_origin"] == "human"


def test_seq_increments(tmp_path):
    save_patch(str(tmp_path), make_patch())
    save_patch(str(tmp_path), make_patch(delta_sec=0.5,
                                         after=PatchWindow(start=12.8, end=16.3)))
    assert list_patches(str(tmp_path)) == ["patch_001", "patch_002"]


def test_load_unknown(tmp_path):
    with pytest.raises(KeyError):
        load_patch(str(tmp_path), "patch_999")


def test_inverse_restores(tmp_path):
    p = make_patch()
    inv = inverse(p)
    assert inv.before == p.after and inv.after == p.before
    assert inv.delta_sec == -p.delta_sec
    assert inverse(inv) == p  # 往返一致
    save_patch(str(tmp_path), p)
    save_patch(str(tmp_path), inv)  # 回滚 patch 也落盘（审计链）
    assert list_patches(str(tmp_path)) == ["patch_001", "patch_002"]
