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
from src.modules.correction import accept_correction, propose_correction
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


def _import_job_projection(workspace_dir: str) -> dict:
    """C-086-B：Import Job 可观察性——阶段状态来自真实执行状态
    （checkpoint stages 派生），前端不得模拟进度（§7 状态真实性）。

    用户语言阶段（契约 §3）：pending → extracting → structuring →
    planning → building → completed；现有管线三阶段映射：
    normalize → extracting（提取项目信息）、plan_axes → planning
    （分析章节关系）、compile_storyboard → building（构建故事蓝图）。
    """
    ws = Path(workspace_dir)
    cp = _read(ws / "runtime" / "checkpoint.json")
    if not cp:
        return {"status": "pending", "stage_index": 0, "stage_total": 3,
                "stage_label": "准备分析"}
    order = [("normalize", "extracting", "提取项目信息"),
             ("plan_axes", "planning", "分析章节关系"),
             ("compile_storyboard", "building", "构建故事蓝图")]
    stages = cp.get("stages", {})
    done = 0
    for key, status, label in order:
        if stages.get(key) == "done":
            done += 1
            continue
        return {"status": status, "stage_index": done + 1,
                "stage_total": len(order), "stage_label": label}
    return {"status": "completed", "stage_index": len(order),
            "stage_total": len(order), "stage_label": "完成"}


def _projection() -> dict:
    """Runtime → UI 投影（只读派生，对齐 UI-Interaction 投影原则）。"""
    ws = Path(DEFAULT_WS_DIR)
    if not (ws / "runtime" / "checkpoint.json").exists():
        return {"exists": False, "workspace_dir": str(ws),
                "import_job": _import_job_projection(str(ws))}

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

    # C-079（Phase 1-B）：Scenes 已确认数——只读派生（数 scene_* 资产 +
    # scene_plan steps 总数），不写版本、不触 Runtime
    plan = _read(ws / "scenes" / "scene_plan.json")
    total = sum(len(ch.get("steps", [])) for ch in (plan or {}).get("chapters", []))
    confirmed = len([a for a in ArtifactStore(str(ws)).all_artifacts()
                     if a.startswith("scene_")]) if total else 0

    # C-081（Phase 1-C）：scene_plan 投影增强——每 step 附 scene 资产摘要
    # （Scene Card 数据源；只读派生，不改写 scene_plan.json）
    if plan:
        from src.services.scene_handoff import confirmed_scene
        _sc_store = ArtifactStore(str(ws))
        for ch in plan.get("chapters", []):
            for s in ch.get("steps", []):
                doc = confirmed_scene(_sc_store, s["step_id"])
                if doc:
                    c = doc["content"]
                    s["scene"] = {"confirmed": True, "type": c.get("type", ""),
                                  "purpose": c.get("purpose", "")}
                else:
                    s["scene"] = None

    # P1 #3：Scene Proposal 待确认列表——真实状态派生（ProposalService），
    # GUI 不拥有本地事实（Accept 后列表消失；reload 后 state identical）
    from src.services.proposal import ProposalService
    pending_scene_proposals = []
    for p in ProposalService(str(ws)).get_pending():
        if (p.get("type") == "creation"
                and p.get("target", {}).get("artifact_id") == "scene"):
            pending_scene_proposals.append({
                "proposal_id": p["proposal_id"],
                "step_id": p.get("target", {}).get("step_id"),
            })

    # A-041（Step 0）：Pending Actions 三件套——pending_modifications（C-083
    # Mutation Proposal actionable pending）。Projection ≠ Domain Object：
    # 只给 attention item（id/summary/source），full proposal 由 Mutation
    # Area 按需加载（loadProposal(id)）。source 现状唯一入口为用户意图
    # （经 Assistant 转发）；quality 来源后续由"创建修正任务"入口补充。
    _t_store = ArtifactStore(str(ws))
    _timeline_doc = _t_store.read("timeline")
    _timeline_version = f"v{_timeline_doc['version']}" if _timeline_doc else ""
    pending_modifications = []
    for p in ProposalService(str(ws)).get_pending():
        if p.get("type") == "modification":
            pending_modifications.append({
                "id": p["proposal_id"],
                "type": "mutation_proposal",
                "source": "user",
                "status": "pending",
                "target": {
                    "artifact": p.get("target", {}).get("artifact_id", "script"),
                    "timeline_version": _timeline_version,
                },
                "summary": p.get("change_summary", ""),
            })

    return {
        "exists": True,
        "workspace_dir": str(ws),
        # C-086-B：Import Job 阶段（真实执行状态派生，非前端模拟）
        "import_job": _import_job_projection(str(ws)),
        "preset": _read(ws / "config" / "preset.json"),
        "generation_context": _read(ws / "runtime" / "generation_context.json"),
        "checkpoint": _read(ws / "runtime" / "checkpoint.json"),
        "scenes": {"confirmed": confirmed, "total": total},
        "consistency": (ir or {}).get("metadata", {}).get("consistency", []),
        "review": review,
        "script": _read(ws / "planning" / "script.json"),
        "outline": _read(ws / "planning" / "outline.json"),
        "scene_plan": plan,
        # P1 #3：Scene Proposal 待确认列表（真实状态派生；Accept 后消失）
        "pending_scene_proposals": pending_scene_proposals,
        # A-041（Step 0）：Mutation Proposal 待确认（attention item，非
        # full proposal——Projection ≠ Domain Object）
        "pending_modifications": pending_modifications,
        # M4-06B（C-047 ③）：生产链投影——done/stale 来自 Artifact 存在性
        # + 版本边纯计算（只读派生）；final 卡直读 final_artifact 元数据，
        # GUI 不重新拼事实（C-047 ①）
        "production": _production_chain(str(ws)),
        # M5-04（C-051）：Correction 投影——pending proposals + 消费链；
        # timeline 只读投影（target 下拉 + Preview 计算源，GUI 不重算）
        "corrections": _corrections_projection(str(ws)),
        "timeline": _timeline_projection(str(ws)),
        # M6-02（C-054）：Quality Dashboard 投影——最新 Report +
        # 已归档 signals（只读派生；Report 是视图不拥有事实）
        "quality": _quality_projection(str(ws)),
    }


def _production_chain(workspace_dir: str) -> dict:
    """audio → timeline → render → final 状态链（Artifact 事实投影）。"""
    store = ArtifactStore(workspace_dir)

    def stage(aid: str):
        doc = store.read(aid)
        return {"done": doc is not None,
                "version": doc["version"] if doc else 0,
                "stale": store.is_stale(aid) if doc else False,
                "generated_from": doc.get("generated_from", []) if doc else []}

    chain = {
        "audio": stage("audio_manifest"),
        "timeline": stage("timeline"),
        "render": stage("render_execution"),
        "final": stage("final_artifact"),
    }
    # C-081（Phase 1-C）：audio stage 附 chapters（试听数据源——manifest
    # 只读透传 audio_artifact/duration；不含任何 generation 入口）
    # C-085：audio 完整性投影——状态来自真实 artifact completeness
    # （manifest chapters + checkpoint failed 章节），非 checkpoint
    # 粗粒度；status 枚举冻结 missing/partial/done（无 processing/
    # retrying 等 Runtime 态）；checkpoint 只读，不写任何文件
    audio = store.read("audio_manifest")
    plan = _read(Path(workspace_dir) / "scenes" / "scene_plan.json")
    expected = len(plan.get("chapters", [])) if plan else 0
    completed = len(audio["content"].get("chapters", [])) if audio else 0
    cp = _read(Path(workspace_dir) / "runtime" / "checkpoint.json")
    ag = ((cp or {}).get("stages", {}).get("audio_generate")) or {}
    failed = sorted(k for k, v in ag.items() if v == "failed")
    if audio:
        chain["audio"]["chapters"] = [{
            "chapter_id": c.get("chapter_id", ""),
            "audio_artifact": c.get("audio_artifact", ""),
            "duration": c.get("duration", 0),
        } for c in audio["content"].get("chapters", [])]
    if expected:
        if completed == 0:
            chain["audio"]["status"] = "missing"
        elif completed < expected or failed:
            chain["audio"]["status"] = "partial"
        else:
            chain["audio"]["status"] = "done"
    else:
        chain["audio"]["status"] = "missing"
    chain["audio"]["expected_chapters"] = expected
    chain["audio"]["completed_chapters"] = completed
    chain["audio"]["failed_chapters"] = failed
    # C-087（ADR-001）：source_version 声明——Timeline IR = 唯一 Source
    # Version；派生 Artifact 声明其来源（render/final 取 generated_from
    # 真实引用；audio 取当前 timeline 版本——与 timeline 同源于当前
    # narrative 状态）。投影只读派生，不写 artifact（V1 读不写纪律）。
    tl_ver = chain["timeline"]["version"] if chain["timeline"]["done"] else 0
    for aid in ("audio", "render", "final"):
        st = chain.get(aid) or {}
        gf = next((e.get("version") for e in st.get("generated_from", [])
                   if e.get("artifact") == "timeline"), None)
        if aid == "audio":
            st["source_version"] = f"timeline_v{tl_ver}" if tl_ver else None
        else:
            st["source_version"] = f"timeline_v{gf}" if gf else None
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


def _fetch_repo_readme(url: str) -> tuple[str, bytes]:
    """GitHub Repo URL → README 素材（raw.githubusercontent.com）。

    仅支持 https://github.com/owner/repo 形态；main/master 分支依次
    尝试；失败 → ValueError（不伪造素材——C-076 Phase 6）。
    """
    import re
    import urllib.request
    m = re.match(r"https?://github\.com/([^/]+)/([^/]+)/?$",
                 url.strip())
    if not m:
        raise ValueError(f"仅支持 GitHub 仓库 URL: {url}")
    owner, repo = m.group(1), m.group(2)
    for branch in ("main", "master"):
        raw = (f"https://raw.githubusercontent.com/{owner}/{repo}/"
               f"{branch}/README.md")
        try:
            with urllib.request.urlopen(raw, timeout=15) as r:
                return f"{repo}_README.md", r.read()
        except Exception:
            continue
    raise ValueError(f"无法获取 {owner}/{repo} 的 README"
                     f"（网络不可达或仓库不存在）")


@router.post("/workspace")
async def create_workspace(file: UploadFile | None = File(None),
                           preset: str = Form(""),
                           repo_url: str = Form("")):
    """创建工作区并运行剧本管线（A-011）。preset 解析唯一发生点。

    source 二选一：上传文件（file）或 GitHub Repo URL（repo_url——
    C-076 Phase 6：拉取 README 作为源素材，input_source 记录 URL）。
    """
    if file is None and not repo_url:
        return JSONResponse({"ok": False,
                             "error": "需要 source 文件或 GitHub Repo URL"},
                            status_code=400)
    try:
        # 临时目录内保存素材：input_source 记录真实来源（A-011 意图事实）
        tmpdir = tempfile.mkdtemp(prefix="cn_script_src_")
        try:
            if repo_url:
                source_name, source_bytes = _fetch_repo_readme(repo_url)
            else:
                source_name = (file.filename or "source.md") \
                    .replace("\\", "_").replace("/", "_")
                source_bytes = await file.read()
            tmp_path = str(Path(tmpdir) / source_name)
            Path(tmp_path).write_bytes(source_bytes)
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


@router.post("/production/generate")
async def generate_production_chain():
    """媒体生产链执行入口（C-076 Phase 7 铺平：GUI 走完 audio→timeline→render）。

    checkpoint 语义（done skip / failed 重试）由各 run_* 内置——
    全链调用安全；Final Composition 单独由 /compose 触发。
    """
    from src.ui.events import emit
    ws = _ws()
    steps = ["audio", "timeline", "render_execution"]
    executed, skipped = [], []
    try:
        for step in steps:
            emit("RenderStarted", {"action": f"run_{step}"})
            if step == "audio":
                result = await asyncio.to_thread(ws.run_audio)
            elif step == "timeline":
                result = await asyncio.to_thread(ws.run_timeline)
            else:
                result = await asyncio.to_thread(ws.run_render_execution)
            emit("RenderCompleted", {"action": f"run_{step}"})
            if result.get("skipped"):
                skipped.append(step)
            else:
                executed.append(step)
        return _projection() | {"chain_result": {
            "executed": executed, "skipped": skipped}}
    except ValueError as e:
        emit("ErrorOccurred", {"tool": "production_generate", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        emit("ErrorOccurred", {"tool": "production_generate", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.post("/scenes/propose")
async def propose_scenes():
    """scene_plan 全部未确认 steps → Scene Proposals（C-042 Handoff）。

    确定性映射（system_default，无 LLM）；不落 scene 资产——
    Human accept 才写（C-027）。已确认的 step skip。
    """
    try:
        from src.models.creative_preset import CreativePreset
        from src.services.proposal import ProposalService
        from src.services.scene_handoff import \
            propose_scene_from_plan as handoff
        from src.utils.file_io import read_json
        ws = Path(DEFAULT_WS_DIR)
        plan = read_json(str(ws / "scenes" / "scene_plan.json"))
        preset = None
        preset_path = ws / "config" / "preset.json"
        if preset_path.exists():
            preset = CreativePreset.model_validate(
                read_json(str(preset_path)))
        store = ArtifactStore(DEFAULT_WS_DIR)
        svc = ProposalService(DEFAULT_WS_DIR)
        created, skipped = [], []
        for ch in plan.get("chapters", []):
            for s in ch.get("steps", []):
                step_id = s["step_id"]
                if store.read(f"scene_{step_id}"):
                    skipped.append(step_id)
                    continue
                r = handoff(store, step_id, preset=preset)
                svc.create({"proposal_id": r["proposal_id"],
                            "type": "creation",
                            "target": {"artifact_id": "scene",
                                       "step_id": step_id},
                            "change_summary": f"Scene {step_id} handoff"
                                              f"（{r['payload']['scene']['type']}）",
                            "impact_set": ["scene", "render_manifest"],
                            "payload": r["payload"],
                            "decision_origin": "system_default"})
                created.append(step_id)
        return _projection() | {"scene_handoff": {
            "created": created, "skipped": skipped}}
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.post("/scenes/{proposal_id}/accept")
async def accept_scene(proposal_id: str):
    """Human Decision：接受 Scene Proposal → scene 资产（先 apply 后 transition）。"""
    try:
        from src.services.proposal import ProposalService
        from src.services.scene_plan import apply_scene
        store = ArtifactStore(DEFAULT_WS_DIR)
        svc = ProposalService(DEFAULT_WS_DIR)
        prop = svc.get(proposal_id)
        if prop["type"] != "creation" or prop["target"].get("artifact_id") != "scene":
            raise ValueError(f"非 scene 提案: {proposal_id}")
        if prop["status"] == "accepted":
            raise ValueError(f"提案已应用: {proposal_id}")
        version = apply_scene(store, prop["payload"]["scene"], proposal_id)
        svc.transition(proposal_id, "accepted")
        from src.ui.events import emit
        emit("SceneAccepted", {"proposal_id": proposal_id,
                               "step_id": prop["target"].get("step_id"),
                               "version": version})
        asset_id = (f"scene_{prop['payload'].get('scene_id')}"
                    if prop["payload"].get("scene_id") else "scene")
        return _projection() | {"scene_accept": {
            "proposal_id": proposal_id, "artifact_id": asset_id,
            "version": version}}
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


# ── C-083 Modification Loop：修改意图 → Change Proposal → Approval → 应用 ──

@router.post("/modification/propose")
async def propose_modification(body: dict):
    """用户修改意图 → Modification Proposal（AI 只产候选不落盘，A-007 语义）。

    - intent 必填；target 定位失败（unresolved）→ 返回候选目标列表让用户选；
    - 候选生成（LLM 改写 narration）失败 → fallback 原文本（不产新事实）；
    - proposal 落 ProposalService（type=modification），approval 走既有链。
    """
    try:
        from src.llm.factory import create_planning_provider
        from src.modules.modification import (ExpectedImpact, ModificationProposal,
                                              ModificationTarget, derive_impact,
                                              generate_candidates, operation_for,
                                              resolve_target)
        from src.services.proposal import ProposalService
        import uuid
        raw = str(body.get("intent", "")).strip()
        if not raw:
            return JSONResponse({"ok": False, "error": "需要修改意图"},
                                status_code=400)
        result = resolve_target(DEFAULT_WS_DIR, raw)
        if result["unresolved"]:
            return {"ok": False, "unresolved": True,
                    "candidates": result["candidates"], "intent": raw}
        target = ModificationTarget(**result["target"])
        llm = create_planning_provider() if _llm_available() else None
        candidate = generate_candidates(llm, DEFAULT_WS_DIR, target, raw)
        payload = ModificationProposal(
            proposal_id=f"mod_{uuid.uuid4().hex[:8]}",
            target=target,
            change_intent=raw,
            operation=operation_for(raw),
            reason=f"用户意图：{raw}",
            candidate=candidate,
            expected_impact=ExpectedImpact(**derive_impact(DEFAULT_WS_DIR,
                                                           {"target": target.model_dump()})),
        )
        svc = ProposalService(DEFAULT_WS_DIR)
        svc.create({"proposal_id": payload.proposal_id, "type": "modification",
                    "target": {"artifact_id": "script",
                               "level": target.level, "ref": target.ref},
                    "change_summary": raw, "impact_set": payload.expected_impact.scenes,
                    "payload": payload.model_dump(),
                    "decision_origin": "system_default"})
        return {"ok": True, "proposal": payload.model_dump()}
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.post("/modification/{proposal_id}/approve")
async def approve_modification(proposal_id: str):
    """Human Decision：接受 Modification Proposal → 候选落盘（script.json 新
    版本，v1 immutable）→ regenerate 信号（前端触发既有生产链重跑）。"""
    try:
        from src.services.proposal import (ProposalService,
                                           accept_modification_proposal)
        store = ArtifactStore(DEFAULT_WS_DIR)
        svc = ProposalService(DEFAULT_WS_DIR)
        r = accept_modification_proposal(store, svc, proposal_id)
        from src.ui.events import emit
        emit("ModificationApplied", {"proposal_id": proposal_id,
                                     "version": r.get("version")})
        return _projection() | {"modification_accept": r}
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except KeyError as e:
        return JSONResponse({"ok": False, "error": f"未知提案: {e}"},
                            status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.get("/modification/{proposal_id}")
async def get_modification_proposal(proposal_id: str):
    """A-041（Step 6）：full proposal 按需加载——Projection ≠ Domain Object：
    pending_modifications 只含 attention item，明细由本端点提供（Mutation Area
    的 ProposalDetail 数据源）。"""
    try:
        from src.services.proposal import ProposalService
        svc = ProposalService(DEFAULT_WS_DIR)
        p = svc.get(proposal_id)
        if p.get("type") != "modification":
            raise ValueError(f"非 modification 提案: {proposal_id}")
        payload = p.get("payload", {}) if isinstance(p.get("payload"), dict) else {}
        return {"ok": True, "proposal": {
            "proposal_id": p["proposal_id"],
            "status": p.get("status", "proposed"),
            "change_summary": p.get("change_summary", ""),
            **payload,
        }}
    except KeyError as e:
        return JSONResponse({"ok": False, "error": f"未知提案: {e}"},
                            status_code=400)
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.post("/modification/{proposal_id}/reject")
async def reject_modification(proposal_id: str):
    """A-041（Step 6）：Human Decision——拒绝 Modification Proposal
    （transition rejected，不产生任何事实变更）。"""
    try:
        from src.services.proposal import ProposalService
        svc = ProposalService(DEFAULT_WS_DIR)
        svc.transition(proposal_id, "rejected")
        return _projection() | {"modification_reject": proposal_id}
    except KeyError as e:
        return JSONResponse({"ok": False, "error": f"未知提案: {e}"},
                            status_code=400)
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.post("/modification/rollback")
async def rollback_modification(body: dict):
    """C-087 A4（ADR-001）：rollback = 创建新版本（历史不可变）。

    target_version 快照内容 → script 新版本（vN+1，operation=rollback）
    → 清 checkpoint audio（重生成信号）。UI 交互后置（C-087 无 UI）。
    """
    try:
        from src.services.rollback import rollback_script
        target = int(body.get("target_version", 0))
        if target < 1:
            raise ValueError("target_version 必须 ≥ 1")
        r = await asyncio.to_thread(rollback_script, DEFAULT_WS_DIR, target)
        return _projection() | {"rollback": r}
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


def _llm_available() -> bool:
    """按 config 判断 LLM 是否可用（无 key → fallback 原文，不中断）。"""
    try:
        from src.config import DEEPSEEK_API_KEY, ANTHROPIC_API_KEY
        return bool(DEEPSEEK_API_KEY or ANTHROPIC_API_KEY)
    except Exception:
        return False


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


# ── M5-04（C-051）：Timeline Correction Review ────────────────────────

def _timeline_projection(workspace_dir: str) -> dict:
    """Timeline 只读投影（GUI target 下拉 + Preview before 源；不重算）。"""
    doc = ArtifactStore(workspace_dir).read("timeline")
    if doc is None:
        return {"exists": False, "version": 0, "tracks": []}
    return {"exists": True, "version": doc["version"],
            "tracks": doc["content"]["tracks"]}


def _corrections_projection(workspace_dir: str) -> dict:
    """Correction 投影：pending proposals（type=correction）+ 消费链。

    GUI 只显示人类可读视图（类型/目标/delta/before/after）——patch_id
    属技术视图（C-051 ⑥：Patch 不直接暴露给普通用户）。
    """
    from src.services.proposal import ProposalService
    svc = ProposalService(workspace_dir)
    pending = []
    for p in svc.get_pending():
        if p.get("type") != "correction":
            continue
        patch = p.get("payload", {}).get("patch", {})
        pending.append({
            "proposal_id": p["proposal_id"],
            "patch_type": patch.get("patch_type"),
            "target": patch.get("target"),
            "delta_sec": patch.get("delta_sec"),
            "before": patch.get("before"),
            "after": patch.get("after"),
        })
    doc = ArtifactStore(workspace_dir).read("timeline")
    applied = (doc.get("meta", {}) or {}).get("applied_patches", []) if doc else []
    return {"pending": pending, "applied": applied}


def _parse_correction_body(body: dict):
    """构造 TimelinePatch（不落盘）——preview/propose 共用。

    before 来自 timeline 当前窗口（事实），after 由 patch operation
    计算（非 AI 生成）；C-051 ④：这里只构造，不写任何 Artifact。
    """
    from src.models.timeline_patch import (PatchProvenance, PatchTarget,
                                           PatchWindow, TimelinePatch)
    store = ArtifactStore(DEFAULT_WS_DIR)
    doc = store.read("timeline")
    if doc is None:
        raise ValueError("缺失 timeline（先 script timeline 组装）")
    ptype = body.get("patch_type", "")
    target = body.get("target", {})
    try:
        delta = float(body.get("delta_sec", 0))
    except (TypeError, ValueError):
        raise ValueError(f"delta_sec 非法: {body.get('delta_sec')!r}")
    track = next((t for t in doc["content"]["tracks"]
                  if t["type"] == target.get("track")), None)
    if track is None:
        raise ValueError(f"timeline 无 {target.get('track')} 轨道")
    item = next((i for i in track["items"] if i["ref"] == target.get("item_ref")),
                None)
    if item is None:
        raise ValueError(f"未找到目标项: {target.get('item_ref')}")
    if ptype == "subtitle_shift":
        after = {"start": round(item["start"] + delta, 3),
                 "end": round(item["end"] + delta, 3)}
    elif ptype == "scene_duration_adjustment":
        after = {"start": item["start"], "end": round(item["end"] + delta, 3)}
    elif ptype == "audio_boundary_alignment":
        after = {"start": round(item["start"] + delta, 3), "end": item["end"]}
    else:
        raise ValueError(f"未知 patch_type: {ptype}")
    return TimelinePatch(
        patch_type=ptype,
        target=PatchTarget(track=target["track"], item_ref=target["item_ref"]),
        delta_sec=delta,
        before=PatchWindow(start=item["start"], end=item["end"]),
        after=PatchWindow(**after),
        created_from=PatchProvenance(source="correction_review",
                                     timeline_version=doc["version"]))


@router.post("/correction/preview")
async def correction_preview(body: dict):
    """M5-04 Preview：只计算 before/after，不落盘不改 Artifact（C-051 ④）。"""
    try:
        patch = _parse_correction_body(body)
        return {"ok": True, "patch_type": patch.patch_type,
                "target": patch.target.model_dump(),
                "delta_sec": patch.delta_sec,
                "before": patch.before.model_dump(),
                "after": patch.after.model_dump(),
                "base_version": patch.created_from.timeline_version}
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)


@router.post("/correction/propose")
async def correction_propose(body: dict):
    """M5-04 propose：patch 落盘 + correction proposal（human intent，C-051 ②⑤）。"""
    from src.ui.events import emit
    try:
        patch = _parse_correction_body(body)
        result = await asyncio.to_thread(propose_correction, DEFAULT_WS_DIR, patch)
        emit("CorrectionProposed", {"proposal_id": result["proposal_id"],
                                    "patch_type": patch.patch_type,
                                    "target": patch.target.item_ref})
        return _projection()
    except ValueError as e:
        emit("ErrorOccurred", {"tool": "correction", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        emit("ErrorOccurred", {"tool": "correction", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.post("/correction/confirm")
async def correction_confirm(body: dict):
    """M5-04 confirm：accept → apply（成功才 transition，decision_log C-035）。"""
    from src.ui.events import emit
    try:
        proposal_id = str(body.get("proposal_id", ""))
        result = await asyncio.to_thread(accept_correction, DEFAULT_WS_DIR, proposal_id)
        emit("CorrectionApplied", {"proposal_id": proposal_id,
                                   "timeline_version": result["timeline_version"]})
        return _projection()
    except ValueError as e:
        emit("ErrorOccurred", {"tool": "correction", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        emit("ErrorOccurred", {"tool": "correction", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


# ── M6-02（C-054）：Quality Dashboard ───────────────────────────

def _quality_projection(workspace_dir: str) -> dict:
    """Quality 投影：最新 Report + 已归档 signals + assisted proposals
    （只读派生）。

    Report 是视图不拥有事实（C-054 ①）——GUI 只展示 Report 引用
    的 signal 视图，不重新解释/不排序/无优先级字段（C-054 ⑥）；
    候选是解释（C-055 ②），不进入 M5 pending（C-055 ⑤）。
    """
    from src.modules.quality_signal import latest_report, list_proposals, list_signals
    report = latest_report(workspace_dir)
    signals = list_signals(workspace_dir)
    proposals = list_proposals(workspace_dir)
    return {"exists": report is not None, "report": report,
            "signals": signals, "proposals": proposals}


@router.get("/quality")
def quality_view():
    """Quality Dashboard 投影（只读；无 collect 无 report → exists False）。"""
    return _quality_projection(DEFAULT_WS_DIR)


@router.post("/quality/collect")
async def quality_collect():
    """M6-02 collect + report（C-054 ⑤ snapshot 策略）：collect 新
    signals（追加归档）→ generate report（新 snapshot，旧 Report
    不变化）。动作薄壳（C-027：执行无 Proposal）；观察层不改 Artifact。
    """
    from src.modules.quality_signal import collect_signals, generate_report
    from src.ui.events import emit
    try:
        signals = await asyncio.to_thread(collect_signals, DEFAULT_WS_DIR)
        report = await asyncio.to_thread(generate_report, DEFAULT_WS_DIR)
        emit("QualityCollected", {
            "signals": len(signals),
            "report": report["report_id"],
            "error": report["summary"]["error"],
            "warning": report["summary"]["warning"],
        })
        return _quality_projection(DEFAULT_WS_DIR)
    except ValueError as e:
        emit("ErrorOccurred", {"tool": "quality", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        emit("ErrorOccurred", {"tool": "quality", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.post("/quality/candidates")
async def quality_candidates():
    """M6-03（C-055 ③）：Signal Pattern + Template → 候选修正提案。

    确定性模板映射（无 LLM）；只读 signal 归档；候选落盘
    quality/assisted_proposals/；不产生 Artifact Version（F1）。
    """
    from src.modules.quality_signal import generate_candidates
    from src.ui.events import emit
    try:
        produced = await asyncio.to_thread(generate_candidates, DEFAULT_WS_DIR)
        emit("QualityCollected", {"candidates": len(produced)})
        return _quality_projection(DEFAULT_WS_DIR)
    except ValueError as e:
        emit("ErrorOccurred", {"tool": "quality", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        emit("ErrorOccurred", {"tool": "quality", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.post("/quality/proposals/{proposal_id}/review")
async def quality_proposal_review(proposal_id: str):
    """M6-03（C-055 ⑥）：候选 → accepted_for_review（进入 M5 Review）。

    只改候选展示状态；修复仍走 M5 治理链（F2——Human Proposal →
    TimelinePatch）。
    """
    from src.modules.quality_signal import set_proposal_status
    from src.ui.events import emit
    try:
        await asyncio.to_thread(set_proposal_status, DEFAULT_WS_DIR,
                                proposal_id, "accepted_for_review")
        emit("CorrectionProposed", {"assisted": proposal_id,
                                    "stage": "review"})
        return _quality_projection(DEFAULT_WS_DIR)
    except ValueError as e:
        emit("ErrorOccurred", {"tool": "quality", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        emit("ErrorOccurred", {"tool": "quality", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.post("/quality/proposals/{proposal_id}/dismiss")
async def quality_proposal_dismiss(proposal_id: str):
    """M6-03（C-055 F3）：候选 dismissed——错误建议允许存在，正常路径。"""
    from src.modules.quality_signal import set_proposal_status
    try:
        await asyncio.to_thread(set_proposal_status, DEFAULT_WS_DIR,
                                proposal_id, "dismissed")
        return _quality_projection(DEFAULT_WS_DIR)
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


# ── M7-01（C-057）：Production State Projection ──────────────────

@router.get("/production/state")
def production_state():
    """M7-01 生产状态投影（C-057）：Artifact Graph → 人类可读视图。

    只读 GET（无动作端点——F5：GUI 只能查看，不能 Regenerate/Apply/
    Fix）；投影不注册 ArtifactStore（runtime/production_state.json
    为 Derived Cache，可删重建，F2）。
    """
    from src.modules.production_intelligence import project_state
    return project_state(DEFAULT_WS_DIR)


@router.get("/production/impact")
def impact_reports():
    """M7-02（C-058 ⑦）：已归档 Impact 快照（只读投影）。"""
    from src.modules.production_intelligence import list_impact_reports
    return {"reports": list_impact_reports(DEFAULT_WS_DIR)}


@router.post("/production/impact/analyze")
async def impact_analyze(body: dict):
    """M7-02（C-058）：source artifact 变化 → 受影响范围投影。

    解释性视图（不决定生产动作——无 /apply /regenerate 端点，
    F4）；快照追加归档 runtime/impact_reports/（不注册 ArtifactStore，
    F1）；direct/transitive 完全由依赖边推导（F2/F3）。
    """
    from src.modules.production_intelligence import analyze_impact
    try:
        src = str(body.get("source_artifact", {}).get("type", ""))
        report = await asyncio.to_thread(analyze_impact, DEFAULT_WS_DIR, src)
        return report
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.get("/production/plans")
def production_plans():
    """M7-03（C-059 Snapshot）：已归档 Regeneration Plan 快照（只读）。"""
    from src.modules.production_intelligence import list_plans
    return {"plans": list_plans(DEFAULT_WS_DIR)}


@router.post("/production/plan")
async def production_plan(body: dict):
    """M7-03（C-059）：Impact Report + Artifact Graph → 生产恢复建议图。

    生成可审查计划，不执行/不批准/不修改（F1 hash invariant）；
    step 来自 Capability Registry 引用既有 run_*（C-059 ②⑤）；
    无 apply/run 端点（F4）；Plan 无 approvedBy/approvedAt（F5）。
    """
    from src.modules.production_intelligence import generate_plan
    try:
        impact_ref = str(body.get("impact_report_ref", ""))
        src = str(body.get("source_change", {}).get("artifact", ""))
        plan = await asyncio.to_thread(generate_plan, DEFAULT_WS_DIR,
                                       impact_ref, src)
        return plan
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.get("/production/approvals")
def production_approvals():
    """M7-04（C-060）：已归档 ExecutionApproval 只读投影。"""
    from src.modules.production_intelligence import list_approvals
    return {"approvals": list_approvals(DEFAULT_WS_DIR)}


@router.post("/production/approval")
async def production_approval_create(body: dict):
    """M7-04（C-060）：plan → pending ExecutionApproval（只授权不执行）。

    F1：创建 approval 不修改任何生产 Artifact（只写
    runtime/approvals/）。
    """
    from src.modules.production_intelligence import create_approval
    try:
        plan_id = str(body.get("plan_id", ""))
        approval = await asyncio.to_thread(create_approval, DEFAULT_WS_DIR,
                                           plan_id)
        return approval
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.post("/production/approval/{approval_id}/approve")
async def production_approval_approve(approval_id: str):
    """M7-04（C-060）：pending → approved（stale 校验）→ 触发既有 run_*。

    人工授权门（F3 approved_by=user 结构性冻结）；F2 stale plan →
    reject；F4 复用 run_render_execution/run_final_composition；
    F5 事件序 ExecutionApproved → RenderStarted → RenderCompleted。
    """
    from src.modules.production_intelligence import approve_execution
    try:
        result = await asyncio.to_thread(approve_execution, DEFAULT_WS_DIR,
                                         approval_id)
        return result
    except ValueError as e:
        emit("ErrorOccurred", {"tool": "approval", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        emit("ErrorOccurred", {"tool": "approval", "error": str(e)})
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.post("/production/approval/{approval_id}/reject")
async def production_approval_reject(approval_id: str):
    """M7-04（C-060）：pending → rejected（不产生任何变更）。"""
    from src.modules.production_intelligence import reject_approval
    try:
        result = await asyncio.to_thread(reject_approval, DEFAULT_WS_DIR,
                                         approval_id)
        return result
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@router.post("/correction/reject")
async def correction_reject(body: dict):
    """M5-04 reject：不产生变更（Proposal 状态 rejected，C-051 ⑤）。"""
    from src.services.proposal import ProposalService, reject_proposal
    try:
        proposal_id = str(body.get("proposal_id", ""))
        await asyncio.to_thread(reject_proposal, ProposalService(DEFAULT_WS_DIR),
                                proposal_id)
        return _projection()
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)
