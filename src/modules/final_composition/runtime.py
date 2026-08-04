"""Final Composition Runtime（M4-06A，A-018/C-046）— Chapter Render
Artifact → Final Composition → Final Media Artifact。

按 Timeline 语义合成：章节顺序 = timeline audio track 顺序（不是用户
任意序）；final_manifest.json 落盘（renders/final_manifest.json）；
结果注册 ArtifactStore artifact "final_artifact"（generated_from =
[{timeline, vN}, {render_execution, vN}] → 任一变化 → 单跳 stale；
可追溯句: timeline v2 + chapter render artifacts = final media）。

Gate（验收 1）：无 timeline / 无 render_execution → reject；任一章节
render 产物文件缺失 → reject（不生成半成品 final）。

checkpoint：stages.composition 单阶段 done——章节渲染失败只重试章节
（render_execution resume 语义不变，不重新生成已渲染章节）。

reconcile：内容相同不 bump 版本（防假 stale，同 timeline 模式）。
"""

from __future__ import annotations

from pathlib import Path

from src.core.artifacts import ArtifactStore
from src.models.final_manifest import (CompositionPolicy, FinalArtifact,
                                       FinalChapter, FinalManifest,
                                       FinalOutput)
from src.models.render_job import TimelineRef
from src.models.timeline import TimelineIR
from src.modules.final_composition.provider import (EXT_BY_COMPOSER,
                                                    FORMAT_BY_COMPOSER,
                                                    create_composer)
from src.utils.file_io import read_json, write_json

FINAL_ARTIFACT = "final_artifact"
FINAL_MANIFEST_PATH = "renders/final_manifest.json"
FINAL_OUTPUT_DIR = "renders/final"
FINAL_OUTPUT_NAME = "video"
COMPOSITION_CHECKPOINT_KEY = "composition"


def run_final_composition(workspace_dir: str, provider=None,
                          store: ArtifactStore | None = None) -> dict:
    """render_execution 章节 → final media（确定性顺序 + 注册 + checkpoint）。

    provider: CompositionProvider（缺省 mock）或 provider id 字符串。
    """
    ws = Path(workspace_dir)
    store = store or ArtifactStore(str(ws))

    tl_doc = store.read("timeline")
    if tl_doc is None:
        raise ValueError("缺失 timeline（先 script timeline 组装）——"
                         "最终合成的语义锚点未建立")
    re_doc = store.read("render_execution")
    if re_doc is None:
        raise ValueError("缺失 render_execution（先 script render-execute）")
    re_content = re_doc["content"]

    # 章节序 = render_execution 章节序（执行时按 timeline audio track 推导）
    chapters = re_content.get("chapters", [])
    if not chapters:
        raise ValueError("render_execution 无章节产物——先 script render-execute")

    missing = [c.get("artifact", "") for c in chapters
               if not (ws / c.get("artifact", "")).exists()]
    if missing:
        raise ValueError("章节渲染产物缺失（先 script render-execute 补齐）："
                         f"{sorted(missing)}")

    manifest = FinalManifest(
        final_manifest_version="1.0",
        timeline_ref=TimelineRef(artifact="timeline", version=tl_doc["version"]),
        chapters=[FinalChapter(chapter_id=c["chapter_id"],
                               render_ref=c["artifact"]) for c in chapters],
        composition=CompositionPolicy(method="concat", transition="none"))

    composer, composer_id = _resolve_composer(provider)
    out_path = ws / FINAL_OUTPUT_DIR / (
        FINAL_OUTPUT_NAME + EXT_BY_COMPOSER.get(composer_id, ".mock"))

    # 合成是廉价确定性操作：总是重合成，reconcile 决定是否写（防内容
    # 不变虚增版本；checkpoint 仅作记录——skip 合成会在上游变化时留下
    # 旧媒体文件 + 新依赖边的错配）
    res = composer.compose(manifest.model_dump(), str(ws), str(out_path))
    artifact = str(res["artifact"]).replace("\\", "/")

    duration = round(sum(float(c.get("duration", 0.0)) for c in chapters), 3)
    content = FinalArtifact(
        final_manifest_version="1.0",
        timeline_ref=TimelineRef(artifact="timeline", version=tl_doc["version"]),
        composition=manifest.composition,
        chapters=manifest.chapters,
        output=FinalOutput(
            artifact=artifact,
            format=FORMAT_BY_COMPOSER.get(composer_id, composer_id)),
        duration=duration).model_dump()
    write_json(str(ws / FINAL_MANIFEST_PATH), manifest.model_dump())

    status = _reconcile(store, content, tl_doc["version"], re_doc["version"])
    _save_checkpoint(ws)

    return {"ok": True,
            "artifact": FINAL_ARTIFACT,
            "output": artifact,
            "format": content["output"]["format"],
            "duration": duration,
            "timeline_version": tl_doc["version"],
            "render_execution_version": re_doc["version"],
            "chapters": [c["chapter_id"] for c in chapters],
            "status": status}


# ── 内部 ──────────────────────────────────────────────────────────────

def _resolve_composer(provider):
    if provider is None or isinstance(provider, str):
        pid = provider or "mock"
        return create_composer(pid), pid
    return provider, getattr(provider, "provider_id", "custom")


def _save_checkpoint(ws: Path) -> None:
    cp_path = ws / "runtime" / "checkpoint.json"
    cp = read_json(str(cp_path)) if cp_path.exists() else {"stages": {}}
    cp.setdefault("stages", {})[COMPOSITION_CHECKPOINT_KEY] = "done"
    write_json(str(cp_path), cp)


def _reconcile(store: ArtifactStore, content: dict, timeline_version: int,
               render_execution_version: int) -> str:
    edges = [{"artifact": "timeline", "version": timeline_version},
             {"artifact": "render_execution",
              "version": render_execution_version}]
    cur = store.read(FINAL_ARTIFACT)
    if cur is None:
        store.write(FINAL_ARTIFACT, content, generated_from=edges)
        return "written"
    if cur.get("content") == content and cur.get("generated_from") == edges:
        return "skipped"
    if cur.get("content") == content:
        store.update_content(FINAL_ARTIFACT, content, generated_from=edges)
        return "edges_updated"
    store.write(FINAL_ARTIFACT, content, generated_from=edges)
    return "written"
