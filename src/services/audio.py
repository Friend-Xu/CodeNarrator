"""Audio Artifact Generation（M2 Commit 3）— script-to-audio artifact flow。

验证 Storyboard → Media Artifact 第一条生产链（不是音频系统）：
Storyboard Unit → TTS → audio_<step_id> 资产（版本化 + generated_from script）。

- TTS adapter：EdgeTTS（复用 v1 audio_pipeline 保留模块）/ MockTTS（确定性，单测/模板模式）
- Execution State（生成中）不入 Artifact——完成才写资产
- 音频文件版本化命名：audio/audio_<step_id>_v<N>.mp3（Preflight 验证通过）
- step.audio 指针：artifact_id 不带版本（C-006）
"""

from pathlib import Path

from src.core.artifacts import ArtifactStore

DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"


class MockTTS:
    """确定性 TTS（单测/模板模式）：固定 duration + boundaries，写假 mp3 字节。"""

    def __init__(self, voice=DEFAULT_VOICE, duration_per_char: float = 0.1):
        self.voice = voice
        self._per_char = duration_per_char

    def synthesize(self, text: str, output_path: str) -> list[dict]:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(f"mock-tts:{text}".encode("utf-8"))
        duration = round(len(text) * self._per_char, 2)
        return [{"text": text[:8], "offset": 0.0, "duration": duration}]


class EdgeTTSAdapter:
    """真实 TTS：复用 v1 audio_pipeline 的 EdgeTTSClient（方案书第十一章保留模块）。

    boundaries 单位为秒（v1 返回 100ns ticks，此处转换）。
    """

    def __init__(self, voice=DEFAULT_VOICE, rate: str = "+40%"):
        self.voice = voice
        self.rate = rate

    def synthesize(self, text: str, output_path: str) -> list[dict]:
        from src.modules.audio_pipeline.synthesizer import EdgeTTSClient
        client = EdgeTTSClient(voice=self.voice, rate=self.rate)
        words = client.synthesize(text, output_path)
        if not words:
            raise RuntimeError("TTS 未返回 sentence boundaries")
        return [{"text": w["text"], "offset": round(w["offset"] / 1e7, 3),
                 "duration": round(w["duration"] / 1e7, 3)} for w in words]


def _duration_from_boundaries(words: list[dict]) -> float:
    return round(max(w["offset"] + w["duration"] for w in words), 2)


def generate_audio(store: ArtifactStore, step_id: str, tts=None) -> dict:
    """ScriptStep → audio 资产（版本化 + generated_from script 对应版本）。

    返回 {ok, artifact_id, version, duration, path}；Execution State 不入资产。
    voice 来源（M3 Phase 2）：voice_identity 资产（Human 选择的身份）优先，
    未确认 → 默认 Xiaoxiao。
    """
    sc = store.read("script")
    if not sc:
        raise RuntimeError("script 不存在，先 write_script")
    step = None
    for ch in sc["content"]["chapters"]:
        for s in ch["steps"]:
            if s["id"] == step_id:
                step = s
    if step is None:
        raise KeyError(f"step 不存在: {step_id}")

    if tts is None:
        from src.services.voice import voice_id_for
        tts = MockTTS(voice=voice_id_for(store, step_id))
    artifact_id = f"audio_{step_id}"
    audio_dir = store.root / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    version = store.current_version(artifact_id) + 1
    rel_path = f"audio/{artifact_id}_v{version}.mp3"
    boundaries = tts.synthesize(step["narration"], str(store.root / rel_path))
    actual = _duration_from_boundaries(boundaries)

    content = {
        "step_id": step_id,
        "voice_id": getattr(tts, "voice", DEFAULT_VOICE),
        "path": rel_path,
        "expected_duration": float(step.get("duration_sec", 0)),
        "actual_duration": actual,
        "word_boundaries": boundaries,
    }
    v = store.write(artifact_id, content,
                    generated_from=[{"artifact": "script",
                                     "version": store.current_version("script")}])
    # step.audio 指针（artifact_id 不带版本，C-006）
    if step.get("audio") != {"artifact_id": artifact_id}:
        step["audio"] = {"artifact_id": artifact_id}
        store.update_content("script", sc["content"])
    return {"ok": True, "artifact_id": artifact_id, "version": v,
            "duration": actual, "path": rel_path}


def audio_segments(store: ArtifactStore) -> list[dict]:
    """AudioSegment 投影（C-026：媒体观察投影，非时间组合原语）。"""
    out = []
    for aid in store.all_artifacts():
        if not aid.startswith("audio_"):
            continue
        doc = store.read(aid)
        c = doc["content"]
        out.append({"artifact_id": aid, "step_id": c.get("step_id"),
                    "version": doc["version"], "status": doc["status"],
                    "expected": c.get("expected_duration", 0),
                    "actual": c.get("actual_duration", 0),
                    "path": c.get("path", ""), "voice_id": c.get("voice_id", "")})
    return out
