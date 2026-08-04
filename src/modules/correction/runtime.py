"""Timeline Correction Runtime（M5-03，A-022/C-050）— 已确认 Patch 的确定性执行器。

TimelinePatch → Patch Executor → Timeline vN+1。定位：事实修复机制，
不是编辑能力（C-050 滑坡红线：大量编辑需求 → 重新评估视频编辑器领域，
不扩 Patch）。

流程：load timeline → version anchor check → duplicate check →
before check → apply in memory → validate → register vN+1
（generated_from 边保持原样——patch 不改变依赖；render/final 单跳
stale，C-036）。无 LLM、无自动检测、无自动对齐。

scene_duration_adjustment 后序吸收：target 之后的章内 scene items
start 顺延 delta；章尾 item end 锚定 audio 章尾；target 为章末
scene → reject（无后序吸收者）。
"""

from __future__ import annotations

import re
from pathlib import Path

from src.core.artifacts import ArtifactStore
from src.models.timeline_patch import TimelinePatch
from src.services.timeline_patch import load_patch, save_patch

TIMELINE_ARTIFACT = "timeline"
_EPS = 1e-6


def apply_patch(workspace_dir: str, patch: TimelinePatch,
                store: ArtifactStore | None = None) -> dict:
    """Timeline vN + Patch → Timeline vN+1（确定性；验收 A~D 全部在此）。"""
    ws = Path(workspace_dir)
    store = store or ArtifactStore(str(ws))

    doc = store.read(TIMELINE_ARTIFACT)
    if doc is None:
        raise ValueError("缺失 timeline（先 script timeline 组装）")

    meta = doc.get("meta", {}) or {}
    applied = list(meta.get("applied_patches", []))
    # 消费状态先于版本锚点：已消费的 patch 直接拒绝（比 stale 更精确；
    # 若先查版本，重复应用会被 stale 检查先拦截，消费链形同虚设）
    if patch.patch_id and patch.patch_id in applied:
        raise ValueError(f"patch 已应用（消费链）: {patch.patch_id}")

    cur_version = doc["version"]
    base = patch.created_from.timeline_version
    if base != cur_version:
        raise ValueError(f"stale patch: 基于 timeline v{base}，当前 v{cur_version}"
                         "（不 rebase——先应用其依赖补丁或重建）")

    content = dict(doc["content"])
    tracks = content["tracks"]
    patch_after = {k: getattr(patch.after, k) for k in ("start", "end")}

    if patch.patch_type in ("subtitle_shift", "audio_boundary_alignment"):
        _apply_window(tracks, patch, patch_after)
    else:  # scene_duration_adjustment：后序吸收
        _apply_scene_duration(tracks, patch)

    timeline = _validate_timeline(tracks, content)
    store.write(TIMELINE_ARTIFACT, timeline, generated_from=doc.get("generated_from"),
                meta={"applied_patches": applied + [patch.patch_id]
                      if patch.patch_id else applied})
    return {"ok": True, "timeline_artifact": TIMELINE_ARTIFACT,
            "timeline_version": cur_version + 1,
            "patch_id": patch.patch_id, "status": "applied"}


def _apply_window(tracks: list[dict], patch: TimelinePatch, after: dict) -> None:
    """subtitle_shift：平移（start/end 同移）；audio_boundary_alignment：
    start 对齐（end 不动——schema 已保证 after.end == before.end）。"""
    item = _find_item(tracks, patch)
    item["start"] = after["start"]
    if patch.patch_type == "subtitle_shift":
        item["end"] = after["end"]


def _apply_scene_duration(tracks: list[dict], patch: TimelinePatch) -> None:
    """scene_duration_adjustment：后序吸收（章内重分配，音频锚点不变）。"""
    delta = patch.delta_sec
    audio_track = next(t for t in tracks if t["type"] == "audio")
    scene_track = next(t for t in tracks if t["type"] == "scene")
    scene_item = _find_item(tracks, patch)

    chapter = next((a for a in audio_track["items"]
                    if scene_item["start"] >= a["start"] - _EPS
                    and scene_item["end"] <= a["end"] + _EPS), None)
    if chapter is None:
        raise ValueError(f"scene 不在任何音频章窗内: {patch.target.item_ref}")

    chapter_items = [i for i in scene_track["items"]
                     if i["start"] >= chapter["start"] - _EPS
                     and i["end"] <= chapter["end"] + _EPS]
    idx = chapter_items.index(scene_item)
    if idx == len(chapter_items) - 1:
        raise ValueError("章末 scene 不可调整（无后序吸收者——正 delta 破章尾"
                         "锚点，负 delta 破坏连续性）")
    if patch.after.end > chapter["end"] + _EPS:
        raise ValueError(f"调整超出章窗: target 新 end {patch.after.end} 超过 "
                         f"audio 章尾 {chapter['end']}（delta ≤ 章内剩余时长）")

    scene_item["end"] = patch.after.end
    for follower in chapter_items[idx + 1:]:
        follower["start"] = round(follower["start"] + delta, 3)
        if follower is not chapter_items[-1]:
            follower["end"] = round(follower["end"] + delta, 3)
    # 章尾 item end 锚定 audio 章尾（不随 delta 移动）
    assert abs(chapter_items[-1]["end"] - chapter["end"]) <= _EPS, "章尾锚定"


def _find_item(tracks: list[dict], patch: TimelinePatch) -> dict:
    track = next((t for t in tracks if t["type"] == patch.target.track), None)
    if track is None:
        raise ValueError(f"timeline 无 {patch.target.track} 轨道")
    item = next((i for i in track["items"] if i["ref"] == patch.target.item_ref), None)
    if item is None:
        raise ValueError(f"未找到目标项: {patch.target.item_ref}"
                         f"（track={patch.target.track}）")
    if abs(item["start"] - patch.before.start) > _EPS \
            or abs(item["end"] - patch.before.end) > _EPS:
        raise ValueError(f"target 当前窗口 [{item['start']}, {item['end']}) "
                         f"与 patch.before [{patch.before.start}, {patch.before.end}) "
                         "不符（时间线被外部修改？）")
    return item


def _validate_timeline(tracks: list[dict], content: dict) -> dict:
    """后置校验：scene/audio track 内 start 有序 + 无重叠 + 章内 scene 不越界
    （gap 合法）；subtitle track 只要求 start 有序——平移导致相邻字幕时间
    重叠是字幕修正的合法结果（显示计划事实），非完整性错误。"""
    audio_items = next(t for t in tracks if t["type"] == "audio")["items"]
    for track in tracks:
        items = track["items"]
        for i in range(len(items) - 1):
            if items[i + 1]["start"] < items[i]["start"] - _EPS:
                raise ValueError(f"{track['type']} 轨道失序: "
                                 f"{items[i]['ref']} → {items[i + 1]['ref']}")
            if track["type"] != "subtitle" \
                    and items[i]["end"] > items[i + 1]["start"] + _EPS:
                raise ValueError(f"{track['type']} 轨道重叠: "
                                 f"{items[i]['ref']} [{items[i]['start']}, "
                                 f"{items[i]['end']}) × {items[i + 1]['ref']}")
    scene_track = next(t for t in tracks if t["type"] == "scene")
    for item in scene_track["items"]:
        chapter = next((a for a in audio_items
                        if item["start"] >= a["start"] - _EPS
                        and item["end"] <= a["end"] + _EPS), None)
        if chapter is None:
            raise ValueError(f"scene 越出音频章窗: {item['ref']}")
    return content


# ── Proposal 接线（薄，C-050 ⑧）──────────────────────────────────────

def propose_correction(workspace_dir: str, patch: TimelinePatch,
                       svc=None, store: ArtifactStore | None = None) -> dict:
    """patch 落盘 → type="correction" proposal 引用 patch_id（不 apply）。

    patch_id 由 save_patch 分配；proposal_id = corr_<type>_<item_ref 清洗>。
    """
    ws = Path(workspace_dir)
    patch_id = save_patch(str(ws), patch)
    from src.services.proposal import ProposalService
    svc = svc or ProposalService(str(ws))
    item = re.sub(r"[^0-9a-zA-Z_]", "_", patch.target.item_ref)
    proposal_id = f"corr_{patch.patch_type}_{item}"
    svc.create({"proposal_id": proposal_id,
                "type": "correction",
                "target": {"artifact_id": "timeline"},
                "change_summary": f"{patch.patch_type} on {patch.target.item_ref}"
                                  f"（delta {patch.delta_sec:+.1f}s）",
                "impact_set": ["timeline"],
                "payload": {"patch_id": patch_id, "patch": patch.model_dump()},
                "decision_origin": "human"})
    return {"proposal_id": proposal_id, "patch_id": patch_id}


def accept_correction(workspace_dir: str, proposal_id: str,
                      svc=None, store: ArtifactStore | None = None) -> dict:
    """accept Correction Proposal：apply 成功 → transition accepted（C-035 决策日志）。"""
    from src.services.proposal import ProposalService
    svc = svc or ProposalService(str(workspace_dir))
    prop = svc.get(proposal_id)
    if prop["type"] != "correction" or prop["target"].get("artifact_id") != "timeline":
        raise ValueError(f"非 correction 提案: {proposal_id}")
    patch = load_patch(str(workspace_dir), prop["payload"]["patch_id"])
    result = apply_patch(str(workspace_dir), patch, store=store)
    svc.transition(proposal_id, "accepted")
    return {**result, "proposal_id": proposal_id, "status": "accepted"}
