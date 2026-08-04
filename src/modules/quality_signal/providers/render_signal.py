"""S-R01 Render Artifact Missing（M6-01，A-026/C-053 ⑤）。

检测: checkpoint done 但 render 产物缺失。
- checkpoint.stages.render_execution[ch] == "done"（声称已渲染）
- 但 render_execution artifact 缺失，或 artifact 内章节 status == done
  而对应产物文件不存在（renders/final/chapter_<id>.mp4）
- 判据: 文件系统存在性检查（确定性；render artifact = 文件事实）

severity = error（产物缺失是必须处理的结构性问题；severity 是处理
优先级，不是"视频质量差"——C-053 ④）。

输入仅 Artifact Graph + Version Snapshot（无 LLM / 无 GUI / 不修改
任何 Artifact）。
"""

from __future__ import annotations

from src.core.artifacts import ArtifactStore
from src.modules.quality_signal.models import QualitySignal
from src.utils.file_io import read_json


class RenderSignalProvider:
    """渲染产物事实域：声称完成 vs 文件存在。"""

    def collect(self, store: ArtifactStore) -> list[QualitySignal]:
        signals = []
        cp_path = store.root / "runtime" / "checkpoint.json"
        checkpoint = (read_json(str(cp_path))
                      if cp_path.exists() else None)
        re_doc = store.read("render_execution")

        done_chapters: list[str] = []
        if checkpoint:
            stage = checkpoint.get("stages", {}).get("render_execution", {})
            if isinstance(stage, dict):
                done_chapters = [ch for ch, st in stage.items()
                                 if st == "done"]

        # 情形 1: checkpoint 声称 done，但 render_execution artifact 缺失
        if done_chapters and re_doc is None:
            signals.append(QualitySignal(
                signal_version="0.1",
                signal_type="render_artifact_missing",
                severity="error",
                target=dict(artifact_type="render_execution",
                            ref="render_execution"),
                source_artifact=dict(type="checkpoint", version=1),
                generated_from=[],
                evidence=dict(checkpoint_done=list(done_chapters),
                              artifact="render_execution 缺失"),
            ))
            return signals

        if re_doc is None:
            return []

        # 情形 2: artifact 内章节 done，但产物文件不存在
        for ch in re_doc["content"].get("chapters", []):
            if ch.get("status") != "done":
                continue
            rel = ch.get("artifact", "")
            if (store.root / rel).exists():
                continue
            signals.append(QualitySignal(
                signal_version="0.1",
                signal_type="render_artifact_missing",
                severity="error",
                target=dict(artifact_type="render_execution",
                            ref=rel),
                source_artifact=dict(type="render_execution",
                                     version=re_doc["version"]),
                generated_from=[dict(type="checkpoint", version=1)],
                evidence=dict(chapter_id=ch.get("chapter_id", ""),
                              artifact=rel,
                              status="done but file missing"),
            ))
        return signals
