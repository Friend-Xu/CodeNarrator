"""S-S01 Subtitle Boundary Gap（M6-01，A-026/C-053 ⑤）。

检测: subtitle.start/end vs boundary.start/end 差异。
- subtitle = timeline subtitle track items（ref "script/<ch>/<node>"）
- boundary = audio/boundaries/chapter_<id>.boundaries.json segments
  （C-044：boundaries 是 primary temporal source，subtitle = projection）
- 判据: abs(subtitle.start - b.start) > EPSILON 或
       abs(subtitle.end - b.end) > EPSILON → subtitle_boundary_gap

规则常量: SUBTITLE_GAP_EPSILON = 0.1s——subtitle 是 boundary 的投影，
正常组装应精确对齐；超过 0.1s 即事实差异。注意：M5 correction 后
subtitle 可合法偏移（subtitle_shift 是确认的修正结果）——Signal 只
描述事实差异（evidence.offset），不判断"对错"（Signal ≠ Decision，
C-052 ②；reviewed/dismissed 属 M6-02 Report 层）。

实现期修正（C-053 ⑤ 注记）: boundaries 是 chapter 局部时间（音频内
0 起），timeline 是全局连续时间——全局偏移 = 对应章节 audio track
item.start（boundaries.source.audio_artifact 匹配 timeline audio
items ref）；不修正会制造跨章节假阳性 gap。

输入仅 Artifact Graph + Version Snapshot（无 LLM / 无 GUI / 不修改
任何 Artifact）。
"""

from __future__ import annotations

from src.core.artifacts import ArtifactStore
from src.modules.quality_signal.models import QualitySignal
from src.utils.file_io import read_json

SUBTITLE_GAP_EPSILON = 0.1


class SubtitleSignalProvider:
    """字幕边界事实域：subtitle 投影 vs boundary 主源。"""

    def collect(self, store: ArtifactStore) -> list[QualitySignal]:
        tl = store.read("timeline")
        if tl is None:
            return []
        tracks = tl["content"].get("tracks", [])
        audio_track = next((t for t in tracks if t["type"] == "audio"), None)
        audio_items = {i.get("ref"): i for i in
                       (audio_track.get("items", []) if audio_track else [])}
        signals = []
        track = next((t for t in tracks if t["type"] == "subtitle"), None)
        if not track:
            return []
        for item in track.get("items", []):
            ref = item.get("ref", "")
            parts = ref.split("/")
            if len(parts) != 3 or parts[0] != "script":
                continue
            ch_id, node_id = parts[1], parts[2]
            b_path = (store.root / "audio" / "boundaries"
                      / f"chapter_{ch_id}.boundaries.json")
            if not b_path.exists():
                continue
            bd = read_json(str(b_path))
            seg = next((s for s in bd.get("segments", [])
                        if s.get("segment_id") == node_id), None)
            if seg is None:
                continue
            # boundaries 是 chapter 局部时间（音频内 0 起）；timeline 是
            # 全局连续时间——加章节全局偏移（boundaries.source.audio_artifact
            # 匹配 timeline audio track item.start）
            audio_ref = bd.get("source", {}).get("audio_artifact", "")
            offset = float(audio_items.get(audio_ref, {}).get("start", 0.0))
            b_start = round(seg["start"] + offset, 3)
            b_end = round(seg["end"] + offset, 3)
            gaps = {}
            start_gap = round(item["start"] - b_start, 3)
            end_gap = round(item["end"] - b_end, 3)
            if abs(start_gap) > SUBTITLE_GAP_EPSILON:
                gaps["subtitle_start"] = item["start"]
                gaps["boundary_start"] = b_start
                gaps["start_offset"] = start_gap
            if abs(end_gap) > SUBTITLE_GAP_EPSILON:
                gaps["subtitle_end"] = item["end"]
                gaps["boundary_end"] = b_end
                gaps["end_offset"] = end_gap
            if not gaps:
                continue
            signals.append(QualitySignal(
                signal_version="0.1",
                signal_type="subtitle_boundary_gap",
                severity="warning",
                target=dict(artifact_type="timeline", ref=ref),
                source_artifact=dict(type="timeline",
                                     version=tl["version"]),
                generated_from=[dict(type="audio_boundary", version=1)],
                evidence=dict(chapter_id=ch_id, node_id=node_id, **gaps),
            ))
        return signals
