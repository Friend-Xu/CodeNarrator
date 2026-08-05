"""Creator Workspace 后端 — FastAPI + SSE 事件桥（对齐 UI-Interaction v2.3 投影原则）。

- GET  /api/state      项目投影（资产状态/stale/step 列表/AssetRequirement/事件）
- POST /api/tools/<name>  工具调用（薄壳：直通 Core Services，不写业务）
- GET  /api/events     SSE 事件流（工具执行 → 系统事件投影）
- GET  /              静态前端（GUI build 产物；无产物时提示）

投影原则：只读派生（stale 来自 ArtifactStore 计算，UI 不自己算）；
写操作只经工具动作接口。
"""

import asyncio
import json
import sys
from pathlib import Path

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.agent import mcp_server as tools
from src.core.artifacts import ArtifactStore
from src.modules.agent_context.api import router as agent_router
from src.modules.agent_review.api import router as review_router
from src.modules.explanation.api import router as explanation_router
from src.ui.events import _events, _subscribers, emit
from src.ui.script_api import router as script_router

app = FastAPI(title="CodeNarrator Creator Workspace")

# 本地工具：GUI dev server（5173）与 API（8000）跨端口访问
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                   allow_headers=["*"])

# A-012 剧本工作台（Script Domain 控制台：preset 卡 / Intent Diff / 状态投影）
app.include_router(script_router)
# M8-01（A-035/C-062）：Agent Context（只读投影 + build；无行动端点）
app.include_router(agent_router)
# M8-02（A-036/C-064）：Production Explanation（即时解释；无 action/recommendation）
app.include_router(explanation_router)
# M8-03（A-037/C-065~067）：Conversational Review（无状态；action 只进治理）
app.include_router(review_router)

# 后台知识提取：素材收集立即返回，LLM 提取不阻塞 GUI（②知识卡显示"提取中"）
_extraction_tasks: dict[str, asyncio.Task] = {}  # material_id -> task（内存态，重启丢失）
_extraction_lock = asyncio.Lock()  # 串行化知识合并写入（并发收集时按序合并）


def _store() -> ArtifactStore:
    return tools._store()


def _projection() -> dict:
    """Runtime → UI 投影（只读派生，见 UI-Interaction 附录 B）。"""
    store = _store()
    assets = []
    for aid in store.all_artifacts():
        doc = store.read(aid)
        assets.append({
            "artifact_id": aid,
            "version": doc["version"] if doc else 0,
            "status": doc["status"] if doc else "draft",
            "stale": store.is_stale(aid),
        })
    script = store.read("script")
    steps = []
    if script:
        from src.services.scene_plan import M1_VARIANTS, MATRIX
        for ch in script["content"].get("chapters", []):
            for s in ch.get("steps", []):
                intent = s.get("purpose", {}).get("intent", "")
                default_type = MATRIX.get(intent, ["statement"])[0]
                steps.append({"id": s["id"], "narration": s.get("narration", ""),
                              "duration_sec": s.get("duration_sec", 0),
                              "intent": intent,
                              "key_message": s.get("purpose", {}).get("key_message", ""),
                              "visual_hint": s.get("visual_hint", ""),
                              "fact_refs": list(s.get("fact_refs", [])),
                              "scene_type": M1_VARIANTS.get(default_type, default_type),
                              "status": s.get("status", "draft")})
    scene = store.read("scene")
    scene_view = None
    scene_html = ""
    if scene:
        # 溯源：场景属于哪一步（C-035 边携带 step_id；旧资产缺省 "?"）
        step_id = next((e["step_id"] for e in scene.get("generated_from", [])
                        if e.get("step_id")), "?")
        scene_view = {"type": scene["content"]["type"],
                      "step_id": step_id,
                      "version": scene["version"], "stale": store.is_stale("scene")}
        try:
            from src.renderers.html.registry import HtmlRenderer
            r = HtmlRenderer().render(scene["content"], {})
            scene_html = r["content"]["html"]
        except Exception:
            scene_html = ""  # 场景渲染失败不阻断投影

    from src.services.materialize import asset_requirements, material_requests, material_view
    from src.services.proposal import ProposalService
    from src.services.audio import audio_segments
    from src.services.subtitle import subtitle_segments
    from src.services.quality import quality_view
    from src.services.voice import current_identity
    from src.services.visual import current_direction
    from src.services import decision_log
    materials = material_view(store)
    for m in materials:
        if m["id"] in _extraction_tasks:
            m["extraction"] = "pending"  # 内存态合并：任务在跑即 pending（重启后靠持久化状态）
    knowledge = store.read("knowledge")
    knowledge_facts = []
    if knowledge:
        excluded = set(knowledge["content"].get("excluded_ids", []))
        mat_titles = {m.get("id"): m.get("title", "") for m in materials}
        knowledge_facts = [{"id": f.get("id", ""),
                            "statement": str(f.get("statement", "")),  # 全文，不截断（审阅前提）
                            "source_ref": str(f.get("source_ref", "")),
                            "material_id": f.get("material_id"),
                            "material_title": mat_titles.get(f.get("material_id"), ""),
                            "excluded": f.get("id", "") in excluded}
                           for f in knowledge["content"].get("facts", [])]
    outline = store.read("outline")
    outline_view = None
    if outline:
        c = outline["content"]
        outline_view = {
            "title": str(c.get("title", "")),
            "total_duration_sec": c.get("total_duration_sec", 0),
            "hook": str(c.get("hook", "")),
            "contrarian": str(c.get("contrarian", "")),
            "chapters": [{"title": str(ch.get("title", "")),
                          "purpose": str(ch.get("purpose", "")),
                          "duration_sec": ch.get("duration_sec", 0),
                          "fact_refs": list(ch.get("fact_refs", []))}
                         for ch in c.get("chapters", [])],
        }
    svc = ProposalService(str(store.root))
    pending = svc.get_pending()
    return {
        "assets": assets,
        "steps": steps,
        "scene": scene_view,
        "scene_html": scene_html,
        "knowledge_facts": knowledge_facts,
        "knowledge_extracting": bool(_extraction_tasks),
        "materials": materials,
        "outline": outline_view,
        "asset_requirements": asset_requirements(store),
        "material_requests": material_requests(store),
        "pending_proposals": pending,
        "audio_segments": audio_segments(store),
        "subtitle_segments": subtitle_segments(store),
        "voice_identity": current_identity(store),
        "visual_direction": current_direction(store),
        "quality": quality_view(store),
        # C-034 三区域（Review Queue = 投影，非 Runtime Entity）
        "review_queue": {
            "required_review": [p for p in pending
                                if p.get("execution_policy", "require_review")
                                == "require_review"],
            "suggested_review": [p for p in pending
                                 if p.get("execution_policy") == "auto_apply"
                                 and p.get("significance") == "medium"],
            "decision_history": decision_log.recent(store.root, n=20),
        },
        "stale_view": store.stale_view(),
        "events": _events[-20:],
    }


@app.get("/api/state")
def state() -> dict:
    return _projection()


@app.post("/api/tools/{name}")
async def run_tool(name: str, body: dict) -> JSONResponse:
    fn = getattr(tools, name, None)
    if fn is None or not name.isidentifier() or name.startswith("_"):
        return JSONResponse({"ok": False, "error": f"未知工具: {name}"}, status_code=404)
    # C-037 §6 执行拦截（M3 Phase 4）：human 工具必须经确认流（confirmed: true）
    if tools.AUTHORITY.get(name) == "human" and body.get("confirmed") is not True:
        return JSONResponse(
            {"ok": False,
             "error": f"human-only 工具 {name} 需要 confirmed: true（C-037：决策权归 Human）"},
            status_code=403)
    try:
        # 同步工具放线程执行：TTS 内部 asyncio.run 不能在事件循环里跑；
        # 且慢调用（LLM/TTS）不阻塞 /api/state 与 SSE 事件流
        kwargs = {k: v for k, v in body.items() if k != "confirmed"}
        result = json.loads(await asyncio.to_thread(fn, **kwargs))
    except TypeError as e:
        return JSONResponse({"ok": False, "error": f"参数错误: {e}"}, status_code=400)
    except Exception as e:
        result = {"ok": False, "error": str(e)}

    if name in {"propose_outline", "propose_revision", "propose_finalize"} or result.get("need_user_confirm"):
        emit("ProposalCreated", {"tool": name, "summary": result.get("summary", "")})
    elif result.get("ok"):
        emit("VersionCreated" if name.startswith("apply_") or name.startswith("write_")
             or name in {"select_outline"}
             else "GenerationStarted",
             {"tool": name, "version": result.get("version")})
    else:
        emit("ErrorOccurred", {"tool": name, "error": result.get("error", "")})
    return JSONResponse(result)


@app.post("/api/upload")
async def upload_material(request_id: str = Form(...), file: UploadFile = File(...)) -> JSONResponse:
    """浏览器上传素材：保存到 workspace/assets/，请求 → resolved（P1 Case 1）。"""
    try:
        store = _store()
        asset_dir = store.root / "assets"
        asset_dir.mkdir(exist_ok=True)
        safe = (file.filename or "upload").replace("\\", "_").replace("/", "_")
        target = asset_dir / f"{request_id.replace('/', '_')}_{safe}"
        target.write_bytes(await file.read())
        from src.services.materialize import resolve_material_request
        return JSONResponse(resolve_material_request(
            store, request_id, "upload", note=str(target.relative_to(store.root))))
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)


@app.post("/api/material")
async def collect_material_api(url: str = Form(""), file: UploadFile | None = File(None)) -> JSONResponse:
    """素材收集（C-038 B1）：URL 或文件上传 → material 落盘即返回，知识后台提取。

    Provenance：Material.source = url / 文件名（source_reference），
    本地工程路径不进 Artifact；失败不落资产（E-005 语义延续）。
    提取状态：返回 extraction=pending，投影 knowledge_extracting=true，
    完成经 SSE 通知（ValidationCompleted）。
    """
    try:
        from src.services import materialize
        if file is not None:
            store = _store()
            asset_dir = store.root / "assets"
            asset_dir.mkdir(exist_ok=True)
            safe = (file.filename or "material").replace("\\", "_").replace("/", "_")
            target = asset_dir / safe
            target.write_bytes(await file.read())
            r = await asyncio.to_thread(
                materialize._collect_source, str(target), store,
                source_reference=safe, source_type="file")
        elif url.strip():
            r = await asyncio.to_thread(
                materialize._collect_from_url_source, url.strip(), _store())
        else:
            return JSONResponse({"ok": False, "error": "需要 url 或 file"}, status_code=400)
        _spawn_extraction(r["material_id"], r["title"], r["head"])
        return JSONResponse({"ok": True, "title": r["title"], "material_id": r["material_id"],
                             "facts": 0, "extraction": "pending"})
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)


def _spawn_extraction(material_id: str, title: str | None = None,
                      head: str | None = None) -> None:
    """后台知识提取：标记 pending → LLM 提取 → 状态落盘（done/failed）→ SSE 通知。

    title/head 缺省（重试路径）→ extract_knowledge 从素材记录读 head 快照。
    """
    from src.services.materialize import _set_extraction, extract_knowledge

    _set_extraction(_store(), material_id, "pending")  # update_content，不 bump 版本

    async def run():
        try:
            async with _extraction_lock:
                added = await asyncio.to_thread(
                    extract_knowledge, _store(), material_id, title, head, tools._llm())
            emit("ValidationCompleted", {"tool": "knowledge_extraction",
                                         "material_id": material_id, "facts": added})
        except Exception as e:
            print(f"[server] 知识提取失败: {e}", file=sys.stderr)
            emit("ErrorOccurred", {"tool": "knowledge_extraction", "error": str(e)})
        finally:
            _extraction_tasks.pop(material_id, None)

    _extraction_tasks[material_id] = asyncio.create_task(run())


@app.get("/api/media/{path:path}")
def media(path: str):
    """媒体文件服务（audio 播放 / subtitle SRT / renders/final 最终产物预览）：
    path 相对 workspace 根，限 audio|subtitle|renders/final 内，防路径穿越。
    renders/final + audio 属剧本工作区（M4 管线产物，C-081 音频试听），
    其余属 M1 会话工作区（legacy）。"""
    from pathlib import Path as _P
    if path.startswith(("renders/final/", "audio/")):
        from src.ui.script_api import DEFAULT_WS_DIR
        root = _P(DEFAULT_WS_DIR)
    else:
        root = _P(_store().root)
    p = (root / path).resolve()
    if not path.startswith(("audio/", "subtitle/", "renders/final/")) \
            or not str(p).startswith(str(root.resolve())) or not p.exists():
        return JSONResponse({"error": "media not found"}, status_code=404)
    if path.endswith(".srt"):
        media_type = "text/plain; charset=utf-8"
    elif path.endswith(".mp4"):
        media_type = "video/mp4"
    elif path.endswith(".mp3"):
        media_type = "audio/mpeg"
    else:
        media_type = "text/plain; charset=utf-8"
    return FileResponse(p, media_type=media_type)


@app.get("/api/export")
def export_presentation():
    """M4-01 MVP：当前资产 → 完整 HTML 讲解页（manifest 的可见产物）。"""
    try:
        from src.services.export_html import render_presentation
        return HTMLResponse(render_presentation(_store()))
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=400)


@app.post("/api/material/retry")
async def retry_material_api(body: dict) -> JSONResponse:
    """重试知识提取（失败态恢复）：读回素材记录 head 快照重跑，无需重新上传。

    后台任务与收集共用 _spawn_extraction；完成经 SSE 通知（ValidationCompleted）。
    """
    try:
        from src.services.materialize import _materials_of
        material_id = str(body.get("material_id", ""))
        if not any(m.get("id") == material_id for m in _materials_of(_store())):
            return JSONResponse({"ok": False, "error": f"未知素材: {material_id}"},
                                status_code=404)
        _spawn_extraction(material_id)
        return JSONResponse({"ok": True, "material_id": material_id,
                             "extraction": "pending"})
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)


def _normalize_extraction_state() -> None:
    """启动归一：服务重启中断的 pending 素材 → failed（后台任务已不存在，不再显示"提取中"）。"""
    from src.services.materialize import _materials_of, _set_extraction
    store = _store()
    for m in _materials_of(store):
        if m.get("extraction") == "pending" and m.get("id") not in _extraction_tasks:
            _set_extraction(store, m["id"], "failed", "提取中断（服务重启），点重试")


@app.get("/api/events")
async def events() -> StreamingResponse:
    """SSE：把新事件推给订阅者（投影确定性：同一 Runtime 视图 → 同一事件序列）。"""

    async def gen():
        queue: asyncio.Queue = asyncio.Queue(maxsize=100)
        _subscribers.append(queue)
        try:
            for ev in _events[-20:]:
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
            while True:
                ev = await queue.get()
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
        finally:
            _subscribers.remove(queue)

    return StreamingResponse(gen(), media_type="text/event-stream")


# 静态前端（GUI build 产物优先；无产物时仅 API 可用）
_ui_dist = Path(__file__).resolve().parents[2] / "GUI" / "dist"
if _ui_dist.exists():
    app.mount("/", StaticFiles(directory=str(_ui_dist), html=True), name="ui")


if __name__ == "__main__":
    import os
    import uvicorn
    _normalize_extraction_state()
    port = int(os.environ.get("CODENARRATOR_PORT", "8000"))
    uvicorn.run(app, host="127.0.0.1", port=port)
