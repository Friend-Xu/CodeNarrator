"""VoiceProvider 抽象（M4-03，C-043）— TTS provider 可替换。

接口：generate_audio(text, voice_identity, output_path) → sentence
boundaries（秒）。provider 只改变 audio artifact——不触碰
script/scene/proposal/decision_log（验收 4：Provider Swap）。

MVP = EdgeTTS（快/稳/无 GPU/易验收）；CosyVoice/IndexTTS/OpenVoice
后续只是 provider。speed → rate 映射使 preset voice_direction 消费
生效（voice_id 经确定性映射，非 AI 选择——C-043 Non-goal）。
"""

from __future__ import annotations

from pathlib import Path

DEFAULT_VOICE_ID = "zh-CN-XiaoxiaoNeural"

# voice_direction.style → edge-tts voice_id（确定性系统映射，非 AI 选择）
_VOICE_BY_STYLE = {
    "warm": "zh-CN-XiaoxiaoNeural",
    "clear": "zh-CN-YunxiNeural",
    "calm": "zh-CN-YunjianNeural",
    "energetic": "zh-CN-YunyangNeural",
}

# voice_direction.speed → TTS rate（slow 放慢 / fast 提速）
_RATE_BY_SPEED = {"slow": "-20%", "medium": "+0%", "fast": "+30%"}


class VoiceProvider:
    """TTS provider 基类（接口契约）。"""

    def generate_audio(self, text: str, voice_identity: dict,
                       output_path: str) -> list[dict]:
        """合成 text → output_path 音频文件。

        voice_identity: {"voice_id": str, "provider": str}（生成输入快照）。
        返回 boundaries: [{"text", "offset", "duration"}]（秒）。
        """
        raise NotImplementedError


class EdgeTTSProvider(VoiceProvider):
    """MVP：Edge TTS（免费无需 key）。speed → rate（voice_direction 消费）。"""

    def __init__(self, speed: str = "medium"):
        self.speed = speed

    def generate_audio(self, text: str, voice_identity: dict,
                       output_path: str) -> list[dict]:
        from src.modules.audio_pipeline.synthesizer import EdgeTTSClient
        rate = _RATE_BY_SPEED.get(self.speed, "+0%")
        client = EdgeTTSClient(voice=voice_identity["voice_id"], rate=rate)
        words = client.synthesize(text, output_path)
        if not words:
            raise RuntimeError("TTS 未返回 sentence boundaries")
        return [{"text": w["text"],
                 "offset": round(w["offset"] / 1e7, 3),
                 "duration": round(w["duration"] / 1e7, 3)}
                for w in words]


class MockProvider(VoiceProvider):
    """确定性 provider（单测/模板模式）：按句切分 boundaries + 假音频字节。

    与 EdgeTTS 同构（sentence-level boundaries）——总时长 = len(text) ×
    per_char（按句累计，舍入到 3 位），使 boundary → 节点映射可被
    单测覆盖（A-016 验收 3 的确定性路径）。
    """

    def __init__(self, duration_per_char: float = 0.1):
        self._per_char = duration_per_char

    def generate_audio(self, text: str, voice_identity: dict,
                       output_path: str) -> list[dict]:
        import re
        from pathlib import Path
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(
            f"mock-audio:{voice_identity['voice_id']}:{text}".encode("utf-8"))
        parts = [p for p in re.split(r"(?<=。)", text) if p.strip()] or [text]
        boundaries, offset = [], 0.0
        for part in parts:
            duration = round(len(part) * self._per_char, 3)
            boundaries.append({"text": part, "offset": round(offset, 3),
                               "duration": duration})
            offset += duration
        return boundaries


def resolve_voice_identity(store, preset=None) -> dict:
    """voice 解析链（确定性）：M3 voice_identity 资产（Human 决策）优先；
    preset voice_direction → 确定性映射；默认 Xiaoxiao。

    preset: CreativePreset（config/preset.json 意图事实）或 None。
    返回 {"voice_id", "provider"}（生成输入快照，进 audio_manifest）。
    """
    from src.services.voice import current_identity
    content = current_identity(store)
    if content and content.get("identity", {}).get("voice_id"):
        return {"voice_id": content["identity"]["voice_id"],
                "provider": "edge_tts"}
    if preset is not None and preset.voice_direction:
        style = preset.voice_direction.style.value
        return {"voice_id": _VOICE_BY_STYLE.get(style, DEFAULT_VOICE_ID),
                "provider": "edge_tts"}
    return {"voice_id": DEFAULT_VOICE_ID, "provider": "edge_tts"}
