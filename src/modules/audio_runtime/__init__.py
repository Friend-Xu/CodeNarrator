"""audio_runtime — M4-03 Audio Runtime（C-043）+ M4-04 Boundary Artifact（C-044）。

narration → voice identity → audio artifact → Render Manifest 消费。
provider 可替换（EdgeTTS MVP / Mock 确定性）；checkpoint 可恢复。
audio_manifest 为 ArtifactStore 版本化 artifact（audio regenerate →
vN+1 → timeline 单跳 stale）；boundaries 为时间事实层
（audio/boundaries/chapter_<id>.boundaries.json，subtitle 投影源）。
"""

from .provider import (DEFAULT_VOICE_ID, EdgeTTSProvider, MockProvider,
                       VoiceProvider, resolve_voice_identity)
from .runtime import (AUDIO_CHECKPOINT_KEY, AUDIO_MANIFEST_ARTIFACT,
                      BOUNDARIES_DIR, BOUNDARIES_SUFFIX, run_audio)

__all__ = ["AUDIO_CHECKPOINT_KEY", "AUDIO_MANIFEST_ARTIFACT",
           "BOUNDARIES_DIR", "BOUNDARIES_SUFFIX", "DEFAULT_VOICE_ID",
           "EdgeTTSProvider", "MockProvider", "VoiceProvider",
           "resolve_voice_identity", "run_audio"]
