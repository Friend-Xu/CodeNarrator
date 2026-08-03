"""Audio Pipeline - narration script -> per-step audio files."""
import asyncio
from pathlib import Path
from src.models.script import Script
from src.models.audio import AudioIndex, AudioItem
from src.utils.file_io import read_json, write_json


class EdgeTTSClient:
    """Free TTS via Microsoft Edge TTS (no API key needed)."""

    def __init__(self, voice="zh-CN-XiaoxiaoNeural", rate="+40%"):
        self.voice = voice
        self.rate = rate

    def synthesize(self, text, output_path):
        return asyncio.run(self._synthesize(text, output_path))

    async def _synthesize(self, text, output_path):
        import edge_tts
        communicate = edge_tts.Communicate(text, self.voice, rate=self.rate)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        words = []
        with open(output_path, "wb") as f:
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    f.write(chunk["data"])
                elif chunk["type"] == "SentenceBoundary":
                    words.append({
                        "text": chunk["text"],
                        "offset": chunk["offset"],
                        "duration": chunk["duration"],
                    })

        return words


def synthesize_audio(script_json_path, workspace_dir, tts_client=None):
    script = Script(**read_json(script_json_path))
    ws = Path(workspace_dir) / "audio"
    ws.mkdir(parents=True, exist_ok=True)

    nar_texts = {}
    for section in script.sections:
        for n in section.narration:
            nar_texts[n.id] = n.text

    # Iterate SCENE STEPS so every step gets an audio mapping
    step_nar = _build_step_narration_list(workspace_dir)

    items = []
    synthesized = {}  # nar_id → audio file path
    all_timing = {}   # nar_id → timing data
    for step_id, nar_id in step_nar:
        text = nar_texts.get(nar_id, "")
        if nar_id in synthesized:
            af = synthesized[nar_id]
        else:
            af = str(ws / f"{step_id}.mp3")
            if tts_client and text:
                try:
                    words = tts_client.synthesize(text, af)
                    if words:
                        dur_ms = (words[-1]["offset"] + words[-1]["duration"]) // 10000
                        all_timing[nar_id] = {
                            "audio_file": f"{step_id}.mp3",
                            "duration_ms": dur_ms,
                            "words": [
                                {"text": w["text"],
                                 "start_ms": w["offset"] // 10000,
                                 "end_ms": (w["offset"] + w["duration"]) // 10000}
                                for w in words
                            ],
                        }
                except Exception as e:
                    print(f"  TTS failed for {step_id}: {e}")
            synthesized[nar_id] = af
        status = "ready" if Path(af).exists() else "pending"
        items.append(AudioItem(
            step_id=step_id, text=text, file=af,
            duration_sec=8.0, status=status,
        ))
    idx = AudioIndex(audio_set_id="audio_001", items=items)
    ip = str(ws / "audio_index.json")
    write_json(ip, idx.model_dump())

    # Save word-level timing for narration-driven step transitions
    if all_timing:
        tp = str(ws / "narration_timing.json")
        write_json(tp, all_timing)
        print(f"  Narration timing: {len(all_timing)} entries")

    print(f"  Audio index: {len(items)} tracks")
    return ip, items


def _build_step_narration_list(workspace_dir):
    """Return list of (step_id, narration_ref) from scene_plan.json."""
    sp = Path(workspace_dir) / "scenes" / "scene_plan.json"
    if not sp.exists():
        return []
    try:
        from src.models.scene import ScenePlan
        plan = ScenePlan(**read_json(str(sp)))
        result = []
        seen = set()
        for ch in plan.chapters:
            for s in ch.steps:
                if not s.narration_ref:
                    continue
                result.append((s.step_id, s.narration_ref))
                if s.narration_ref not in seen:
                    seen.add(s.narration_ref)
        return result
    except Exception:
        return []
