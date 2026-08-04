"""Audio Runtime（M4-03，C-043；M4-04，A-016/C-044）— narration → voice
identity → audio artifact + boundary artifact。

per-chapter 音频：章节 narration 文本拼接 → 一次 TTS →
audio/artifacts/chapter_<id>.mp3。产物清单 audio_manifest（ArtifactStore
版本化 artifact——C-044 ④：audio regenerate → vN+1 → timeline 单跳
stale；仅"有新生成章节"时写，全 skip 重跑不虚增版本）。

boundaries（C-044 ①）：provider 返回的 TTS 说话边界持久化为
audio/boundaries/chapter_<id>.boundaries.json（primary temporal
source；subtitle track 是其投影）。boundary → script 节点映射确定性
（文本包含匹配）；任一无匹配 → 整章 text_ratio 回退并标记
（segmentation.method，不伪造精确时间）。

checkpoint（沿用 A-011）：stages.audio_generate per-chapter 状态
done/failed——resume 只重试 failed/缺失章节，不重新生成全部（验收 2）。

边界：audio artifact = 产物，voice_identity = 生成输入（不混淆）；
TTS 失败不中断整批（记录 failed，resume 重试该章）；script 不被修改
（验收 1：Artifact Boundary）。
"""

from __future__ import annotations

from pathlib import Path

from src.models.audio_boundary import (AudioBoundaryArtifact, BoundarySegment,
                                       BoundarySource, SegmentationMethod)
from src.models.audio_manifest import (AudioChapter, AudioManifest,
                                       AudioSourceContext, AudioVoiceIdentity)
from src.models.script import Script
from src.utils.file_io import read_json, write_json

AUDIO_ARTIFACTS_DIR = "audio/artifacts"
AUDIO_EXT = ".mp3"  # Edge TTS 真实输出格式（MVP provider）
AUDIO_MANIFEST_ARTIFACT = "audio_manifest"  # ArtifactStore 版本化（C-044 ④）
AUDIO_CHECKPOINT_KEY = "audio_generate"
BOUNDARIES_DIR = "audio/boundaries"
BOUNDARIES_SUFFIX = ".boundaries.json"


def run_audio(workspace_dir: str, provider=None, preset=None) -> dict:
    """生成全部章节音频（checkpoint 门控）。返回结果 dict。

    provider: VoiceProvider（缺省 EdgeTTSProvider，speed 从 preset 派生）；
    preset: CreativePreset（config/preset.json 意图事实，生成输入）。
    """
    ws = Path(workspace_dir)
    script_path = ws / "planning" / "script.json"
    if not script_path.exists():
        raise RuntimeError("planning/script.json 缺失——先运行剧本段（script create）")
    script = Script(**read_json(str(script_path)))
    if provider is None:
        from src.modules.audio_runtime.provider import EdgeTTSProvider
        speed = preset.voice_direction.speed.value if preset else "medium"
        provider = EdgeTTSProvider(speed=speed)

    from src.core.artifacts import ArtifactStore
    from src.modules.audio_runtime.provider import resolve_voice_identity
    store = ArtifactStore(str(ws))
    voice = resolve_voice_identity(store, preset)
    script_version = (store.read("script") or {}).get("version", 0)

    states = _load_audio_states(ws)
    existing_map = _load_existing_chapters(ws)
    chapters: list[AudioChapter] = []
    failed: list[str] = []
    skipped: list[str] = []
    artifacts_dir = ws / AUDIO_ARTIFACTS_DIR
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    for sec in script.sections:
        ch_id = sec.section_id
        if states.get(ch_id) == "done" and _artifact_path(ws, ch_id).exists():
            if ch_id in existing_map:  # 清单累积：skip 章节条目保留（验收 2）
                chapters.append(AudioChapter(**existing_map[ch_id]))
            skipped.append(ch_id)
            continue
        text = "".join(n.text for n in sec.narration)
        if not text.strip():
            states[ch_id] = "failed"
            failed.append(ch_id)
            continue
        try:
            boundaries = provider.generate_audio(text, voice,
                                                 str(_artifact_path(ws, ch_id)))
            duration = round(max(w["offset"] + w["duration"] for w in boundaries), 2)
            chapters.append(AudioChapter(
                chapter_id=ch_id,
                narration_ref=f"script/{ch_id}",
                audio_artifact=f"{AUDIO_ARTIFACTS_DIR}/chapter_{ch_id}{AUDIO_EXT}",
                duration=duration))
            states[ch_id] = "done"
            _write_boundaries(ws, ch_id, boundaries, sec, voice, script_version)
        except Exception as e:
            states[ch_id] = "failed"
            failed.append(ch_id)
            print(f"  ⚠ [audio] {ch_id} TTS 失败: {e}")

    _save_audio_states(ws, states)

    if chapters and _newly_generated(chapters, skipped):
        # 仅"有新生成章节"写 manifest——全 skip 重跑内容不变，不虚增版本
        # （audio_manifest vN → vN+1 会驱动 timeline 假 stale，C-044 ④）
        manifest = AudioManifest(
            source_context=AudioSourceContext(
                script_version=script_version,
                preset_id=preset.preset_id if preset else "default"),
            voice_identity=AudioVoiceIdentity(**voice),
            chapters=chapters)
        store.write(AUDIO_MANIFEST_ARTIFACT, manifest.model_dump())

    return {"ok": True,
            "chapters": [c.model_dump() for c in chapters],
            "skipped": skipped, "failed": failed,
            "voice_identity": voice}


# ── boundaries（C-044 ①：primary temporal source）────────────────────

def _boundaries_path(ws: Path, chapter_id: str) -> Path:
    return ws / BOUNDARIES_DIR / f"chapter_{chapter_id}{BOUNDARIES_SUFFIX}"


def _write_boundaries(ws: Path, chapter_id: str, boundaries: list[dict],
                      section, voice: dict, script_version: int) -> None:
    """provider boundaries → 节点级边界快照（audio/boundaries/）。"""
    segments, method = _segments_for(section, boundaries)
    artifact = AudioBoundaryArtifact(
        source=BoundarySource(
            audio_artifact=f"{AUDIO_ARTIFACTS_DIR}/chapter_{chapter_id}{AUDIO_EXT}",
            voice_identity=voice,
            script_version=script_version),
        segmentation=SegmentationMethod(method=method),
        segments=[BoundarySegment(**s) for s in segments])
    write_json(str(_boundaries_path(ws, chapter_id)), artifact.model_dump())


def _segments_for(section, boundaries: list[dict]) -> tuple[list[dict], str]:
    """boundaries → 节点级 segments（确定性文本包含匹配，顺序先匹配）。

    全部节点均匹配 → (segments, "boundary")；任一无匹配 → 整章 text_ratio
    回退 (segments, "text_ratio")——不伪造精确时间（C-044 ①）。
    """
    nodes = [n for n in section.narration if (n.text or "").strip()]
    spoken = [b for b in boundaries if (b.get("text") or "").strip()]
    node_bounds: dict[str, list[dict]] = {}
    for b in spoken:
        t = b["text"].strip()
        for n in nodes:
            if t in n.text:
                node_bounds.setdefault(n.id, []).append(b)
                break
    if node_bounds and len(node_bounds) == len(nodes):
        segments = []
        for n in nodes:
            bs = node_bounds[n.id]
            start = min(b["offset"] for b in bs)
            end = max(b["offset"] + b["duration"] for b in bs)
            segments.append({"segment_id": n.id, "text": n.text,
                             "start": round(start, 3), "end": round(end, 3)})
        return segments, "boundary"
    return _text_ratio_segments(nodes, spoken), "text_ratio"


def _text_ratio_segments(nodes, spoken: list[dict]) -> list[dict]:
    """回退：整章 [首 boundary 起点, 末 boundary 终点] 按文本长度比例分配。"""
    if not nodes or not spoken:
        return []
    span_start = min(b["offset"] for b in spoken)
    span_end = max(b["offset"] + b["duration"] for b in spoken)
    total = sum(len(n.text) for n in nodes)
    if total <= 0:
        return []
    segments, cursor = [], span_start
    for n in nodes:
        end = cursor + (span_end - span_start) * len(n.text) / total
        segments.append({"segment_id": n.id, "text": n.text,
                         "start": round(cursor, 3), "end": round(end, 3)})
        cursor = end
    segments[-1]["end"] = round(span_end, 3)  # 舍入闭合
    return segments


# ── checkpoint（A-011 延续）────────────────────────────────────────────

def _load_existing_chapters(ws: Path) -> dict:
    """现有 audio_manifest 章节（resume 时 skip 章节的清单条目保留）。"""
    from src.core.artifacts import ArtifactStore
    doc = ArtifactStore(str(ws)).read(AUDIO_MANIFEST_ARTIFACT)
    if not doc:
        return {}
    return {c.get("chapter_id", ""): c
            for c in doc.get("content", {}).get("chapters", [])}


def _newly_generated(chapters: list[AudioChapter], skipped: list[str]) -> bool:
    """本次运行是否产生新生成章节（全 skip → False → 不写 manifest）。"""
    return any(c.chapter_id not in skipped for c in chapters)


def _load_audio_states(ws: Path) -> dict:
    cp_path = ws / "runtime" / "checkpoint.json"
    if not cp_path.exists():
        return {}
    try:
        s = read_json(str(cp_path)).get("stages", {}).get(AUDIO_CHECKPOINT_KEY)
        return dict(s) if isinstance(s, dict) else {}
    except Exception:
        return {}


def _save_audio_states(ws: Path, states: dict) -> None:
    cp_path = ws / "runtime" / "checkpoint.json"
    cp = read_json(str(cp_path)) if cp_path.exists() else {"stages": {}}
    cp.setdefault("stages", {})[AUDIO_CHECKPOINT_KEY] = states
    write_json(str(cp_path), cp)


def _artifact_path(ws: Path, chapter_id: str) -> Path:
    return ws / AUDIO_ARTIFACTS_DIR / f"chapter_{chapter_id}{AUDIO_EXT}"
