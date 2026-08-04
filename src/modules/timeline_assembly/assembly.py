"""Timeline Assembly（M4-04，A-016/C-044）— 时间事实层的确定性组装。

输入（全部 Artifact/事实，无 LLM）:
  scene_plan       — 步骤序 + narration_ref → script 节点文本
  confirmed scene  — scene_<step_id> 资产（版本锚点）
  audio_manifest   — ArtifactStore 版本化清单（章节时长 + 产物）
  audio boundaries — audio/boundaries/chapter_<id>.boundaries.json

输出: Timeline IR（timeline_version "0.1"），注册 ArtifactStore
  artifact "timeline"，generated_from = scene 资产版本 + audio_manifest
  版本 → C-036 单跳 stale（scene v2 / audio 重生成 → timeline stale）。

语义:
  - 全局连续时间线：chapter N 起始 = 前章时长累积（final render 的
    单一时间事实；Timeline 不复制 timing 到 scene/manifest——三份
    事实禁止，C-044 ③）。
  - scene allocation = text_ratio composition decision
    （metadata.scene_allocation.status:"estimated"，非真实时间——
    C-044 ② 冻结条款）。
  - subtitle track = boundaries projection（非 LLM 生成，C-044 ①）。

reconcile：确定性内容相同 → 不 bump 版本（防下游假 stale）；上游
版本变了但内容不变 → 仅刷新依赖边（update_content，不 bump）。
"""

from __future__ import annotations

from pathlib import Path

from src.core.artifacts import ArtifactStore
from src.models.audio_manifest import AudioManifest
from src.models.scene import ScenePlan
from src.models.script import Script
from src.models.timeline import (SceneAllocationMeta, TimelineIR,
                                 TimelineItem, TimelineMetadata, TimelineTrack)
from src.modules.audio_runtime import BOUNDARIES_DIR, BOUNDARIES_SUFFIX
from src.utils.file_io import read_json, write_json

TIMELINE_ARTIFACT = "timeline"
TIMELINE_CHECKPOINT_KEY = "timeline_assembly"


def assemble_timeline(workspace_dir: str,
                      store: ArtifactStore | None = None) -> dict:
    """scene/audio/boundaries → Timeline IR（确定性；注册 artifact + checkpoint）。

    Raises:
      RuntimeError — scene_plan / script 缺失（先运行剧本段）
      ValueError   — 未确认 scene / 缺失音频 / 缺失 boundaries（输入不完整）
    """
    ws = Path(workspace_dir)
    store = store or ArtifactStore(str(ws))

    scene_plan_path = ws / "scenes" / "scene_plan.json"
    if not scene_plan_path.exists():
        raise RuntimeError("scenes/scene_plan.json 缺失——先运行剧本段（script create）")
    script_path = ws / "planning" / "script.json"
    if not script_path.exists():
        raise RuntimeError("planning/script.json 缺失——先运行剧本段（script create）")
    scene = ScenePlan(**read_json(str(scene_plan_path)))
    script = Script(**read_json(str(script_path)))

    audio_doc = store.read("audio_manifest")
    if audio_doc is None:
        raise ValueError("缺失音频清单（先 script audio 生成）")
    audio_manifest = AudioManifest(**audio_doc["content"])
    audio_map = {c.chapter_id: c for c in audio_manifest.chapters}

    missing_scenes = [s.step_id for ch in scene.chapters for s in ch.steps
                      if store.read(f"scene_{s.step_id}") is None]
    if missing_scenes:
        raise ValueError("未确认的 scene（先 propose_scene_from_plan + "
                         f"accept_scene）: {sorted(missing_scenes)}")

    missing_audio = [ch.chapter_id for ch in scene.chapters
                     if ch.chapter_id not in audio_map]
    if missing_audio:
        raise ValueError("缺失音频（先 script audio 生成）："
                         f"{sorted(missing_audio)}")

    missing_b = [ch.chapter_id for ch in scene.chapters
                 if not _boundaries_path(ws, ch.chapter_id).exists()]
    if missing_b:
        raise ValueError("缺失 audio boundaries（先 script audio 生成）："
                         f"{sorted(missing_b)}")

    node_texts = {(sec.section_id, n.id): n.text
                  for sec in script.sections for n in sec.narration}
    tracks = _build_tracks(scene, node_texts, audio_map, ws)

    timeline = TimelineIR(
        metadata=TimelineMetadata(scene_allocation=SceneAllocationMeta(
            method="text_ratio", status="estimated")),
        tracks=tracks)

    edges = []
    for ch in scene.chapters:
        for s in ch.steps:
            edges.append({"artifact": f"scene_{s.step_id}",
                          "version": store.current_version(f"scene_{s.step_id}")})
    edges.append({"artifact": "audio_manifest", "version": audio_doc["version"]})
    status = _reconcile_timeline(store, timeline.model_dump(), edges)
    _save_checkpoint(ws)

    return {"ok": True,
            "timeline_artifact": TIMELINE_ARTIFACT,
            "chapters": [c.chapter_id for c in scene.chapters],
            "status": status,
            "tracks": [{"type": t.type, "count": len(t.items)} for t in tracks],
            "edges": edges}


# ── track 构建（确定性）──────────────────────────────────────────────

def _build_tracks(scene: ScenePlan, node_texts: dict, audio_map: dict,
                  ws: Path) -> list[TimelineTrack]:
    scene_items: list[TimelineItem] = []
    audio_items: list[TimelineItem] = []
    subtitle_items: list[TimelineItem] = []

    cursor = 0.0  # 全局连续时间线：chapter N 起始 = 前章时长累积
    for ch in scene.chapters:
        ch_audio = audio_map[ch.chapter_id]
        ch_start, ch_dur = cursor, ch_audio.duration

        lens = [len(node_texts.get((ch.chapter_id, s.narration_ref), "") or "")
                for s in ch.steps]
        total = sum(lens)
        if total <= 0:
            lens = [1] * len(lens)
            total = len(lens)
        pos = ch_start
        computed = []
        for s, ln in zip(ch.steps, lens):
            computed.append((s.step_id, pos, pos + ch_dur * ln / total))
            pos += ch_dur * ln / total
        if computed:
            last = computed[-1]
            computed[-1] = (last[0], last[1], ch_start + ch_dur)  # 舍入闭合
        scene_items.extend(
            TimelineItem(ref=f"scene_{sid}", start=round(a, 3), end=round(b, 3))
            for sid, a, b in computed)

        audio_items.append(TimelineItem(
            ref=ch_audio.audio_artifact,
            start=round(ch_start, 3), end=round(ch_start + ch_dur, 3)))

        boundary = read_json(str(_boundaries_path(ws, ch.chapter_id)))
        for seg in boundary.get("segments", []):
            subtitle_items.append(TimelineItem(
                ref=f"script/{ch.chapter_id}/{seg['segment_id']}",
                text=seg["text"],
                start=round(ch_start + seg["start"], 3),
                end=round(ch_start + seg["end"], 3)))

        cursor += ch_dur

    return [TimelineTrack(type="scene", items=scene_items),
            TimelineTrack(type="audio", items=audio_items),
            TimelineTrack(type="subtitle", items=subtitle_items)]


def _reconcile_timeline(store: ArtifactStore, content: dict, edges: list[dict]) -> str:
    """确定性写入：内容相同不 bump（防假 stale）；仅边变 → 刷新边。"""
    cur = store.read(TIMELINE_ARTIFACT)
    if cur is None:
        store.write(TIMELINE_ARTIFACT, content, generated_from=edges)
        return "written"
    if cur.get("content") == content and cur.get("generated_from") == edges:
        return "skipped"
    if cur.get("content") == content:
        store.update_content(TIMELINE_ARTIFACT, content, generated_from=edges)
        return "edges_updated"
    store.write(TIMELINE_ARTIFACT, content, generated_from=edges)
    return "written"


# ── checkpoint ────────────────────────────────────────────────────────

def _boundaries_path(ws: Path, chapter_id: str) -> Path:
    return ws / BOUNDARIES_DIR / f"chapter_{chapter_id}{BOUNDARIES_SUFFIX}"


def _save_checkpoint(ws: Path) -> None:
    cp_path = ws / "runtime" / "checkpoint.json"
    cp = read_json(str(cp_path)) if cp_path.exists() else {"stages": {}}
    cp.setdefault("stages", {})[TIMELINE_CHECKPOINT_KEY] = "done"
    write_json(str(cp_path), cp)
