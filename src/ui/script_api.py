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
    }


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
