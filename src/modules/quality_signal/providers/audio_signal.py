"""S-A01 Audio Duration Mismatch（M6-01，A-026/C-053 ⑤）。

检测: chapter duration != expected narration window。
- actual = audio_manifest.chapters[].duration（audio 是 primary temporal
  source，C-044）
- expected = script narration target_seconds 之和（planning/script.json）
- 判据: abs(actual - expected) > DURATION_MISMATCH_EPSILON

规则常量（C-053 无阈值配置中心——规则固定、结果透明、证据完整）:
DURATION_MISMATCH_EPSILON = 0.5s——target_seconds 是目标窗口，允许
半秒容差；差异超出即事实异常（观察，非"系统认为不好"）。

输入仅 Artifact Graph + Version Snapshot（C-053 ②：无 LLM / 无 GUI /
无用户状态；不修改任何 Artifact）。
"""

from __future__ import annotations

from pathlib import Path

from src.core.artifacts import ArtifactStore
from src.modules.quality_signal.models import QualitySignal
from src.utils.file_io import read_json

DURATION_MISMATCH_EPSILON = 0.5


class AudioSignalProvider:
    """音频时长事实域：audio_manifest vs script 预期窗口。"""

    def collect(self, store: ArtifactStore) -> list[QualitySignal]:
        am = store.read("audio_manifest")
        if am is None:
            return []
        tl = store.read("timeline")
        script_path = store.root / "planning" / "script.json"
        if not script_path.exists():
            return []
        script = read_json(str(script_path))
        sections = {s["section_id"]: s for s in script.get("sections", [])}
        signals = []
        for ch in am["content"].get("chapters", []):
            ch_id = ch["chapter_id"]
            sec = sections.get(ch_id)
            if sec is None:
                continue
            expected = round(sum(n.get("target_seconds", 0)
                                 for n in sec.get("narration", [])), 3)
            actual = round(float(ch.get("duration", 0)), 3)
            delta = round(actual - expected, 3)
            if abs(delta) <= DURATION_MISMATCH_EPSILON:
                continue
            signals.append(QualitySignal(
                signal_version="0.1",
                signal_type="audio_duration_mismatch",
                severity="warning",
                target=dict(artifact_type="audio_manifest",
                            ref=f"chapter/{ch_id}"),
                source_artifact=dict(type="audio_manifest",
                                     version=am["version"]),
                generated_from=[dict(type="script", version=1)] +
                    ([dict(type="timeline", version=tl["version"])]
                     if tl else []),
                evidence={"chapter_id": ch_id,
                          "actual_duration": actual,
                          "expected_duration": expected,
                          "delta": delta},
            ))
        return signals
