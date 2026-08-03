"""Subtitle Artifact Generation（M2 Commit 4）— audio-derived subtitle artifact。

C-026 依赖链：audio → subtitle。SentenceBoundary（audio 资产 word_boundaries）是
唯一时间源：字幕 = 纯格式转换（分段编号 + SRT 时间格式），禁止 LLM 重写 / 断句
优化 / 重切时间 / 字幕压缩——任何文本改写都会引入第二个文本事实源，把系统
拉向 Timeline（M4 范围）。

- generated_from = audio_<step_id>（带版本）：audio 换代 → subtitle stale（单跳）
- 版本化 SRT 文件：subtitle/subtitle_<step_id>_v<N>.srt
- 无 SubtitleSegment Runtime Entity——subtitle_segments 为只读投影（同 AudioSegment）
"""

from src.core.artifacts import ArtifactStore


def _srt_ts(sec: float) -> str:
    """秒 → SRT 时间戳：00:00:01,500（格式转换，不改值）。"""
    ms = round(sec * 1000)
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms_ = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms_:03d}"


def render_srt(segments: list[dict]) -> str:
    """SRT 渲染：编号 + 时间行 + 文本（纯格式转换）。"""
    lines = []
    for seg in segments:
        lines.append(str(seg["index"]))
        lines.append(f"{_srt_ts(seg['offset'])} --> {_srt_ts(seg['end'])}")
        lines.append(seg["text"])
        lines.append("")
    return "\n".join(lines)


def generate_subtitle(store: ArtifactStore, step_id: str) -> dict:
    """audio 资产 → subtitle 资产（SentenceBoundary 唯一时间源，格式转换仅此）。

    返回 {ok, artifact_id, version, path, segment_count, start, end}。
    """
    audio_id = f"audio_{step_id}"
    doc = store.read(audio_id)
    if not doc:
        raise RuntimeError(f"audio 不存在: {audio_id}，先 generate_audio")
    boundaries = doc["content"].get("word_boundaries", [])
    if not boundaries:
        raise RuntimeError(f"audio 无 word_boundaries: {audio_id}")

    segments = [{"index": i, "text": b["text"],
                 "offset": float(b["offset"]), "end": round(b["offset"] + b["duration"], 3)}
                for i, b in enumerate(boundaries, 1)]

    subtitle_id = f"subtitle_{step_id}"
    srt_dir = store.root / "subtitle"
    srt_dir.mkdir(parents=True, exist_ok=True)
    version = store.current_version(subtitle_id) + 1
    rel_path = f"subtitle/{subtitle_id}_v{version}.srt"
    (store.root / rel_path).write_text(render_srt(segments), encoding="utf-8")

    content = {"step_id": step_id, "format": "srt", "path": rel_path,
               "segments": segments}
    v = store.write(subtitle_id, content,
                    generated_from=[{"artifact": audio_id, "version": doc["version"]}])
    return {"ok": True, "artifact_id": subtitle_id, "version": v,
            "path": rel_path, "segment_count": len(segments),
            "start": min(s["offset"] for s in segments),
            "end": max(s["end"] for s in segments)}


def subtitle_segments(store: ArtifactStore) -> list[dict]:
    """SubtitleSegment 投影（只读派生，无 Runtime Entity；与 AudioSegment 同理）。"""
    out = []
    for aid in store.all_artifacts():
        if not aid.startswith("subtitle_"):
            continue
        doc = store.read(aid)
        c = doc["content"]
        segs = c.get("segments", [])
        out.append({"artifact_id": aid, "step_id": c.get("step_id"),
                    "version": doc["version"], "status": doc["status"],
                    "path": c.get("path", ""), "format": c.get("format", "srt"),
                    "segment_count": len(segs),
                    "start": min((s["offset"] for s in segs), default=0.0),
                    "end": max((s["end"] for s in segs), default=0.0)})
    return out
