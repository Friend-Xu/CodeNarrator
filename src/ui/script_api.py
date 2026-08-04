"""Script Workspace API（A-012）— 剧本工作台：投影 + 动作薄壳。

动作只经 ScriptWorkspace（A-011 唯一入口）——UI 禁止直调
axis_planner / compile_storyboard（A-012 验收标准 #2）。
投影只读派生：preset 卡字段来自参数、checkpoint 来自 runtime、
findings 来自产出；UI 不维护状态、不成为第二事实源。
"""

import asyncio
import os
import sys
import tempfile
from pathlib import Path

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import JSONResponse

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.core.artifacts import ArtifactStore
from src.modules.preset_registry import PresetRegistry
from src.modules.script_pipeline import ScriptWorkspace
from src.utils.file_io import read_json

router = APIRouter(prefix="/api/script")

# 默认剧本工作区（环境变量可覆盖；测试 monkeypatch 此变量）
DEFAULT_WS_DIR = os.environ.get(
    "CODENARRATOR_SCRIPT_WS") or str(Path(__file__).resolve().parents[2] / "script_workspace")


def _ws() -> ScriptWorkspace:
    return ScriptWorkspace(DEFAULT_WS_DIR)


def _read(path: Path):
    return read_json(str(path)) if path.exists() else None


def _projection() -> dict:
    """Runtime → UI 投影（只读派生，对齐 UI-Interaction 投影原则）。"""
    ws = Path(DEFAULT_WS_DIR)
    if not (ws / "runtime" / "checkpoint.json").exists():
        return {"exists": False, "workspace_dir": str(ws)}

    ir = _read(ws / "planning" / "project_ir.json")
    review = []
    if ir:
        review = [{
            "chapter_id": ch["id"], "title": ch["title"],
            "nodes": [{
                "id": n["id"],
                "hook": n.get("hook", ""),
                "payoff": n.get("payoff", ""),
                "narration_text": n.get("narration_text", ""),
                "visual_goal": n.get("visual_goal", ""),
                "shot_plan": n.get("shot_plan", ""),
            } for n in ch.get("nodes", [])],
        } for ch in ir.get("chapters", [])]

    return {
        "exists": True,
        "workspace_dir": str(ws),
        "preset": _read(ws / "config" / "preset.json"),
        "generation_context": _read(ws / "runtime" / "generation_context.json"),
        "checkpoint": _read(ws / "runtime" / "checkpoint.json"),
        "consistency": (ir or {}).get("metadata", {}).get("consistency", []),
        "review": review,
        "script": _read(ws / "planning" / "script.json"),
        "outline": _read(ws / "planning" / "outline.json"),
        "scene_plan": _read(ws / "scenes" / "scene_plan.json"),
        # M4-06B（C-047 ③）：生产链投影——done/stale 来自 Artifact 存在性
        # + 版本边纯计算（只读派生）；final 卡直读 final_artifact 元数据，
        # GUI 不重新拼事实（C-047 ①）
        "production": _production_chain(str(ws)),
    }


def _production_chain(workspace_dir: str) -> dict:
    """audio → timeline → render → final 状态链（Artifact 事实投影）。"""
    store = ArtifactStore(workspace_dir)

    def stage(aid: str):
        doc = store.read(aid)
        return {"done": doc is not None,
                "version": doc["version"] if doc else 0,
                "stale": store.is_stale(aid) if doc else False}

    chain = {
        "audio": stage("audio_manifest"),
        "timeline": stage("timeline"),
        "render": stage("render_execution"),
        "final": stage("final_artifact"),
    }
    final = store.read("final_artifact")
    if final:
        # 直读 artifact 元数据（快照）——不重新计算 duration / 不读上游
        chain["final"]["content"] = final["content"]
        chain["final"]["updated_at"] = final.get("updated_at")
    else:
        chain["final"]["content"] = None
        chain["final"]["updated_at"] = None
    return chain


@router.get("/presets")
def presets():
    """可用的创作方向预设（卡面文字由参数派生，前端投影）。"""
    reg = PresetRegistry(DEFAULT_WS_DIR)
    return {"presets": [p.model_dump() for p in reg.list_available()]}


@router.get("/workspace")
def workspace():
    return _projection()


@router.post("/workspace")
async def create_workspace(file: UploadFile | None = File(None),
                           preset: str = Form("")):
    """创建工作区并运行剧本管线（A-011）。preset 解析唯一发生点。"""
    if file is None:
        return JSONResponse({"ok": False, "error": "需要 source 文件"}, status_code=400)
    try:
        # 临时目录内用原文件名保存：input_source 记录真实来源名（A-011 意图事实）
        tmpdir = tempfile.mkdtemp(prefix="cn_script_src_")
        safe = (file.filename or "source.md").replace("\\", "_").replace("/", "_")
        tmp_path = str(Path(tmpdir) / safe)
        try:
            Path(tmp_path).write_bytes(await file.read())
            result = await asyncio.to_thread(
                _ws().create, tmp_path, preset_ref=preset or None)
        finally:
            import shutil
            shutil.rmtree(tmpdir, ignore_errors=True)
        return _projection()
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.post("/workspace/preset")
async def change_preset(body: dict):
    """换预设 = 新意图（A-012）：Intent Diff 预览后 Apply → 全链重跑。"""
    try:
        await asyncio.to_thread(_ws().change_preset, str(body.get("preset_id", "")) or None)
        return _projection()
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.post("/workspace/resume")
async def resume_workspace():
    """从 checkpoint 恢复（消费 config/preset.json，不重新解析）。"""
    try:
        await asyncio.to_thread(_ws().resume)
        return _projection()
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


# ── M4-06B（C-047）：Final Artifact GUI Projection ────────────────────

@router.post("/compose")
async def compose_final():
    """M4-06A Final Composition 入口（C-047 ② 动作薄壳）。

    GUI 只发动作，runtime 在服务端（ScriptWorkspace.run_final_composition）；
    compose 是执行（C-027/C-046 排除项：timing/文件生成），无 Proposal、
    无 confirmed 要求（验收 C 前半）。完成经 SSE 通知。
    """
    from src.ui.events import emit
    try:
        emit("CompositionStarted", {"action": "compose"})
        result = await asyncio.to_thread(_ws().run_final_composition)
        final = ArtifactStore(DEFAULT_WS_DIR).read("final_artifact")
        emit("CompositionCompleted", {
            "artifact": "final_artifact",
            "version": final["version"] if final else 0,
            "duration": result["duration"],
        })
        return _projection()
    except ValueError as e:
        emit("ErrorOccurred", {"tool": "compose", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        emit("ErrorOccurred", {"tool": "compose", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.post("/open-folder")
async def open_folder():
    """打开最终产物目录（Final Output Card 的 [Open Folder]，本地桌面动作）。"""
    import os
    import sys as _sys
    try:
        d = Path(DEFAULT_WS_DIR) / "renders" / "final"
        if not d.exists():
            return JSONResponse({"ok": False, "error": "renders/final 不存在"},
                                status_code=404)
        if _sys.platform != "win32":
            return JSONResponse({"ok": False, "error": "仅 Windows 支持打开文件夹"},
                                status_code=400)
        os.startfile(str(d))
        return {"ok": True, "folder": str(d)}
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)
