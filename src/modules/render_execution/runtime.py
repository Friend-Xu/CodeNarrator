"""Render Execution Runtime（M4-05，A-017/C-045）— Timeline IR → Render
Job → Renderer Adapter → Render Artifact。

per-chapter 执行：timeline audio track 顺序 → provider.render →
renders/final/chapter_<id>.<ext>。执行结果注册 ArtifactStore
artifact "render_execution"（generated_from = [{timeline, vN}] →
timeline vN+1 → render_execution 单跳 stale；可追溯句: timeline v2 +
renderer config = render artifact）。

checkpoint（沿用 A-011）：stages.render_execution per-chapter 状态
done/failed——失败不中断整批，resume 只重试失败/缺失章节（验收 3）。

reconcile：内容相同不 bump 版本（防假 stale，同 timeline 模式）。

Gate（验收 1）：无 timeline → reject；job.timeline_ref.version 与当前
版本不一致 → reject（C-036 RC-2 依赖校验延续）。render_manifest 由
具体 provider 内部消费（视觉声明）；执行层唯一硬输入 = timeline。
"""

from __future__ import annotations

from pathlib import Path

from src.core.artifacts import ArtifactStore
from src.models.render_job import (RenderChapterResult, RenderExecution,
                                   RenderJob, RenderJobOutput, RendererRef,
                                   TimelineRef)
from src.models.timeline import TimelineIR
from src.modules.render_execution.provider import (EXT_BY_PROVIDER,
                                                   FORMAT_BY_PROVIDER,
                                                   create_renderer)
from src.utils.file_io import read_json, write_json

RENDER_EXECUTION_ARTIFACT = "render_execution"
RENDER_CHECKPOINT_KEY = "render_execution"
RENDER_OUTPUT_DIR = "renders/final"


def run_render_execution(workspace_dir: str, provider=None, job=None,
                         store: ArtifactStore | None = None) -> dict:
    """timeline → per-chapter render → render_execution artifact。

    provider: RendererProvider（缺省 mock）或 provider id 字符串；
    job: RenderJob（缺省按 provider 构建）。
    """
    ws = Path(workspace_dir)
    store = store or ArtifactStore(str(ws))

    tl_doc = store.read("timeline")
    if tl_doc is None:
        raise ValueError("缺失 timeline（先 script timeline 组装）——"
                         "Render 执行的时间事实层未建立")

    audio_doc = store.read("audio_manifest")
    if audio_doc is None:
        raise ValueError("缺失音频清单（先 script audio 生成）")

    provider_obj, provider_id = _resolve_provider(provider)
    job = job or RenderJob(
        timeline_ref=TimelineRef(artifact="timeline", version=tl_doc["version"]),
        output=RenderJobOutput(
            format=FORMAT_BY_PROVIDER.get(provider_id, provider_id)),
        renderer=RendererRef(provider=provider_id))
    if job.timeline_ref.version != tl_doc["version"]:
        raise ValueError(
            f"job 引用的 timeline v{job.timeline_ref.version} ≠ 当前 "
            f"v{tl_doc['version']}——执行输入过期（先重新组装 timeline）")

    timeline = TimelineIR(**tl_doc["content"])
    audio_map = {c.get("audio_artifact", ""): c.get("chapter_id", "")
                 for c in audio_doc["content"].get("chapters", [])}
    audio_track = next((t for t in timeline.tracks if t.type == "audio"), None)
    if audio_track is None:
        raise ValueError("timeline 无 audio track——时间事实层不完整")

    states = _load_render_states(ws)
    existing = _load_existing_results(store)
    results: list[RenderChapterResult] = []
    failed: list[str] = []
    skipped: list[str] = []
    out_dir = ws / RENDER_OUTPUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    for item in audio_track.items:
        ch_id = audio_map.get(item.ref)
        if ch_id is None:
            raise ValueError(f"timeline audio ref 无对应章节: {item.ref}")
        out_path = out_dir / f"chapter_{ch_id}{EXT_BY_PROVIDER.get(provider_id, '.mock')}"
        if states.get(ch_id) == "done" and out_path.exists():
            if ch_id in existing:  # 结果累积：skip 章节条目保留（验收 3）
                results.append(RenderChapterResult(**existing[ch_id]))
            skipped.append(ch_id)
            continue
        try:
            res = provider_obj.render(job, str(ws), ch_id,
                                      timeline.model_dump(), str(out_path))
            duration = round(res.get("duration")
                             or (item.end - item.start), 3)
            artifact = str(res["artifact"]).replace("\\", "/")  # 相对路径统一
            results.append(RenderChapterResult(
                chapter_id=ch_id, artifact=artifact,
                duration=duration, status="done"))
            states[ch_id] = "done"
        except Exception as e:
            states[ch_id] = "failed"
            failed.append(ch_id)
            print(f"  ⚠ [render] {ch_id} 渲染失败: {e}")

    _save_render_states(ws, states)

    status = "no_op"
    newly = _newly_rendered(results, skipped)
    if results and newly:
        content = RenderExecution(
            timeline_ref=TimelineRef(artifact="timeline",
                                     version=tl_doc["version"]),
            renderer=RendererRef(provider=provider_id),
            output=job.output,
            chapters=results).model_dump()
        status = _reconcile(store, content, tl_doc["version"])
    elif results:
        status = "skipped"  # 全 skip：无新渲染，不写 artifact

    return {"ok": True,
            "renderer": provider_id,
            "timeline_version": tl_doc["version"],
            "chapters": [c.chapter_id for c in results],
            "skipped": skipped, "failed": failed,
            "artifact": RENDER_EXECUTION_ARTIFACT,
            "status": status}


# ── 内部 ──────────────────────────────────────────────────────────────

def _resolve_provider(provider):
    if provider is None or isinstance(provider, str):
        pid = provider or "mock"
        return create_renderer(pid), pid
    return provider, getattr(provider, "provider_id", "custom")


def _load_render_states(ws: Path) -> dict:
    cp_path = ws / "runtime" / "checkpoint.json"
    if not cp_path.exists():
        return {}
    try:
        s = read_json(str(cp_path)).get("stages", {}).get(RENDER_CHECKPOINT_KEY)
        return dict(s) if isinstance(s, dict) else {}
    except Exception:
        return {}


def _save_render_states(ws: Path, states: dict) -> None:
    cp_path = ws / "runtime" / "checkpoint.json"
    cp = read_json(str(cp_path)) if cp_path.exists() else {"stages": {}}
    cp.setdefault("stages", {})[RENDER_CHECKPOINT_KEY] = states
    write_json(str(cp_path), cp)


def _load_existing_results(store: ArtifactStore) -> dict:
    """现有 render_execution 章节（resume 时 skip 章节的条目保留）。"""
    doc = store.read(RENDER_EXECUTION_ARTIFACT)
    if not doc:
        return {}
    return {c.get("chapter_id", ""): c
            for c in doc.get("content", {}).get("chapters", [])}


def _newly_rendered(results: list[RenderChapterResult],
                    skipped: list[str]) -> bool:
    return any(c.chapter_id not in skipped for c in results)


def _reconcile(store: ArtifactStore, content: dict, timeline_version: int) -> str:
    edges = [{"artifact": "timeline", "version": timeline_version}]
    cur = store.read(RENDER_EXECUTION_ARTIFACT)
    if cur is None:
        store.write(RENDER_EXECUTION_ARTIFACT, content, generated_from=edges)
        return "written"
    if cur.get("content") == content and cur.get("generated_from") == edges:
        return "skipped"
    if cur.get("content") == content:
        store.update_content(RENDER_EXECUTION_ARTIFACT, content,
                             generated_from=edges)
        return "edges_updated"
    store.write(RENDER_EXECUTION_ARTIFACT, content, generated_from=edges)
    return "written"
