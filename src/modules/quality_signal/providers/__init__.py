"""Signal Providers（M6-01）——每个 Provider 独立负责一个事实域。

C-053 ①：Provider 是唯一生产入口（禁 QualityAnalyzer.detect_everything）；
每 provider 输入仅 Artifact Graph + Version Snapshot，输出 QualitySignal[]。
"""

from src.modules.quality_signal.providers.audio_signal import AudioSignalProvider
from src.modules.quality_signal.providers.graph_signal import GraphSignalProvider
from src.modules.quality_signal.providers.render_signal import RenderSignalProvider
from src.modules.quality_signal.providers.scene_signal import SceneSignalProvider
from src.modules.quality_signal.providers.subtitle_signal import SubtitleSignalProvider

PROVIDERS = (AudioSignalProvider, SubtitleSignalProvider,
             SceneSignalProvider, RenderSignalProvider, GraphSignalProvider)

__all__ = ["PROVIDERS", "AudioSignalProvider", "SubtitleSignalProvider",
           "SceneSignalProvider", "RenderSignalProvider",
           "GraphSignalProvider"]
