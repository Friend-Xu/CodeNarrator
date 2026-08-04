"""S-C01 Scene Empty Window（M6-01，A-026/C-053 ⑤）。

检测: scene duration <= 0（timeline scene track item [start, end) 空窗）。
- scene duration = end - start；<= 0 即空窗口（结构性异常，error）
- 实现期修正（C-053 ⑤ 注记）：契约原文含 "or scene without render
  interval"——v0.1 数据模型下 scene 无独立 render 产物（render 是
  chapter 级，renders/final/chapter_<id>），render 覆盖缺失由
  S-R01 render_artifact_missing 负责；本 provider v0.1 只做确定性
  可检测的 duration <= 0。

规则固定（C-053 无阈值配置中心）：空窗判据就是 end - start <= 0，
无阈值参数。

输入仅 Artifact Graph + Version Snapshot（无 LLM / 无 GUI / 不修改
任何 Artifact）。
"""

from __future__ import annotations

from src.core.artifacts import ArtifactStore
from src.modules.quality_signal.models import QualitySignal


class SceneSignalProvider:
    """场景时间事实域：timeline scene track 空窗。"""

    def collect(self, store: ArtifactStore) -> list[QualitySignal]:
        tl = store.read("timeline")
        if tl is None:
            return []
        signals = []
        track = next((t for t in tl["content"].get("tracks", [])
                      if t["type"] == "scene"), None)
        if not track:
            return []
        for item in track.get("items", []):
            duration = round(item["end"] - item["start"], 3)
            if duration > 0:
                continue
            signals.append(QualitySignal(
                signal_version="0.1",
                signal_type="scene_empty_window",
                severity="error",
                target=dict(artifact_type="timeline",
                            ref=item.get("ref", "")),
                source_artifact=dict(type="timeline",
                                     version=tl["version"]),
                generated_from=[],
                evidence=dict(scene_ref=item.get("ref", ""),
                              start=item["start"], end=item["end"],
                              duration=duration),
            ))
        return signals
