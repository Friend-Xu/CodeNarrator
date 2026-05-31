"""Audio Pipeline - narration script -> per-step audio files."""
import asyncio
from pathlib import Path
from src.models.script import Script
from src.models.audio import AudioIndex, AudioItem
from src.utils.file_io import read_json, write_json


class EdgeTTSClient:
    """Free TTS via Microsoft Edge TTS (no API key needed)."""

    def __init__(self, voice="zh-CN-XiaoxiaoNeural"):
        self.voice = voice

    def synthesize(self, text, output_path):
        asyncio.run(self._synthesize(text, output_path))

    async def _synthesize(self, text, output_path):
        import edge_tts
        communicate = edge_tts.Communicate(text, self.voice)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        await communicate.save(output_path)


def synthesize_audio(script_json_path, workspace_dir, tts_client=None):
    script = Script(**read_json(script_json_path))
    ws = Path(workspace_dir) / "audio"
    ws.mkdir(parents=True, exist_ok=True)

    # Build narration_id -> text map
    nar_texts = {}
    for section in script.sections:
        for n in section.narration:
            nar_texts[n.id] = n.text

    # Try to map narration_id -> scene step_id via scene_plan
    nar_to_step = _build_narration_step_map(workspace_dir)

    items = []
    for nar_id, text in nar_texts.items():
        step_id = nar_to_step.get(nar_id, nar_id)
        af = str(ws / f"{step_id}.mp3")
        if tts_client:
            try:
                tts_client.synthesize(text, af)
            except Exception as e:
                print(f"  TTS failed for {step_id}: {e}")
        status = "ready" if tts_client and Path(af).exists() else "pending"
        items.append(AudioItem(
            step_id=step_id, text=text, file=af,
            duration_sec=8.0, status=status,
        ))
    idx = AudioIndex(audio_set_id="audio_001", items=items)
    ip = str(ws / "audio_index.json")
    write_json(ip, idx.model_dump())
    print(f"  Audio index: {len(items)} tracks")
    return ip, items


def _build_narration_step_map(workspace_dir):
    """Map narration_ref -> scene step_id from scene_plan.json."""
    sp = Path(workspace_dir) / "scenes" / "scene_plan.json"
    if not sp.exists():
        return {}
    try:
        from src.models.scene import ScenePlan
        plan = ScenePlan(**read_json(str(sp)))
        return {s.narration_ref: s.step_id for ch in plan.chapters for s in ch.steps if s.narration_ref}
    except Exception:
        return {}
