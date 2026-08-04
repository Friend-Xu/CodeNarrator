"""MCP 工具薄壳（Core Services 的协议层，不写业务）— 对齐拆解 step 7 / 方案书第八章。

工具：collect_material / propose_outline / select_outline / write_script /
rewrite_script_step_narration（候选生成 A-007）/ propose_revision（两段式 propose 端）/
apply_revision（apply 端）/ propose_scene + accept_scene（Scene 创建治理 C-027）/
propose_scene_revision + apply_scene_revision（Scene 修订 C-032）/
render_preview / propose_finalize / apply_finalize（高风险两段式演示）。

Human-only 工具（C-037 §6）：HUMAN_ONLY_TOOLS —— apply/approve/select 类，
防线 = UI 确认流（HTTP）+ MCP 权限系统（直连）；Tool availability ≠
Authority enforcement。

workspace 每项目一目录：环境变量 CODENARRATOR_WORKSPACE 或 --workspace。
"""

import json
import os
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.core.artifacts import ArtifactStore
from src.core.models import RevisionProposal
from src.renderers.html.registry import HtmlRenderer

mcp = FastMCP("code_narrator")

_workspace_dir = os.environ.get("CODENARRATOR_WORKSPACE", "") or str(
    Path(__file__).resolve().parents[2] / "workspace" / "demo")


def _store() -> ArtifactStore:
    return ArtifactStore(_workspace_dir)


def _llm():
    """LLM 按 config 路由（deepseek/anthropic）；无 key → None（fallback 保证不中断）。"""
    try:
        from src.config import (ANTHROPIC_API_KEY, ANTHROPIC_BASE_URL, ANTHROPIC_MODEL,
                                DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL,
                                LLM_PROVIDER)
        if LLM_PROVIDER == "anthropic":
            return (LLMProvider(api_key=ANTHROPIC_API_KEY, model=ANTHROPIC_MODEL,
                                base_url=ANTHROPIC_BASE_URL, api_format="anthropic")
                    if ANTHROPIC_API_KEY else None)
        key = DEEPSEEK_API_KEY or ANTHROPIC_API_KEY
        if not key:
            return None
        from src.llm.llm import LLMProvider
        return LLMProvider(api_key=key, model=DEEPSEEK_MODEL,
                           base_url=DEEPSEEK_BASE_URL, api_format="openai")
    except Exception:
        return None


def _tts():
    """TTS 路由：E2E_TEMPLATE → MockTTS（确定性）；默认 Edge TTS（免费无需 key）。"""
    import os

    from src.services.audio import EdgeTTSAdapter, MockTTS
    return MockTTS() if os.environ.get("E2E_TEMPLATE") else EdgeTTSAdapter()


def _ok(**kw) -> str:
    import json
    return json.dumps({"ok": True, **kw}, ensure_ascii=False)


def _err(exc: Exception) -> str:
    import json
    return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)


@mcp.tool()
def collect_material(source_path: str) -> str:
    """素材收集：文章/目录 → material + knowledge（事实表带源引用）。"""
    try:
        from src.services.materialize import collect
        return _ok(**collect(source_path, _store(), llm=_llm()))
    except Exception as e:
        return _err(e)


@mcp.tool()
def create_project(project_name: str, template: str = "default", workspace_path: str = "") -> str:
    """【Project Lifecycle Entry】创建项目：Workspace Bootstrap（§6.1 骨架 + project.json）。

    GUI 不得自行 mkdir——必须经此工具（P2 边界）；已存在且非空 → 拒绝不覆盖。
    workspace_path 缺省 → <当前项目根>/<project_name>。
    """
    global _workspace_dir
    try:
        from src.services.project import create
        path = workspace_path or str(Path(_workspace_dir).parent / project_name)
        r = create(path, project_name, template)
        _workspace_dir = path
        return _ok(**r)
    except Exception as e:
        return _err(e)


@mcp.tool()
def open_project(workspace_path: str) -> str:
    """【Project Lifecycle Entry】切换当前项目（重启恢复入口，P2 Case 2）。"""
    global _workspace_dir
    try:
        root = Path(workspace_path)
        if not (root / "project.json").exists():
            raise FileNotFoundError(f"非项目目录（缺 project.json）: {workspace_path}")
        _workspace_dir = workspace_path
        return _ok(workspace_path=str(root.resolve()))
    except Exception as e:
        return _err(e)


@mcp.tool()
def list_projects() -> str:
    """项目列表（Application Shell 切换入口）：扫描当前项目根下的项目目录。"""
    try:
        from src.services.project import list_projects
        base = str(Path(_workspace_dir).parent)
        return _ok(projects=list_projects(base))
    except Exception as e:
        return _err(e)


@mcp.tool()
def list_material_requests() -> str:
    """MaterialRequest 投影：scene 引用需求 + 用户响应状态（只读派生）。"""
    try:
        from src.services.materialize import material_requests
        return _ok(requests=material_requests(_store()))
    except Exception as e:
        return _err(e)


@mcp.tool()
def resolve_material_request(request_id: str, action: str, note: str = "") -> str:
    """【User Decision】MaterialRequest 三动作：upload/reference → resolved；
    skip → skipped（显式标记缺口不补，防重复提出）。落盘，刷新后保持。"""
    try:
        from src.services.materialize import resolve_material_request
        return _ok(**resolve_material_request(_store(), request_id, action, note))
    except Exception as e:
        return _err(e)


@mcp.tool()
def upload_material(request_id: str, file_path: str) -> str:
    """上传素材：文件复制到 workspace/assets/，请求 → resolved。"""
    try:
        from src.services.materialize import upload_material
        return _ok(**upload_material(_store(), request_id, file_path))
    except Exception as e:
        return _err(e)


@mcp.tool()
def review_knowledge_fact(fact_id: str, excluded: bool = True) -> str:
    """【User Decision·B 轻量审阅】排除/恢复知识事实——排除后不进大纲生成。

    写操作：knowledge 版本 +1 → 下游（大纲等）需重做（C-036 stale 链）。
    """
    try:
        from src.services.materialize import review_knowledge_fact
        return _ok(**review_knowledge_fact(_store(), fact_id, excluded))
    except Exception as e:
        return _err(e)


@mcp.tool()
def material_delete_preview(material_id: str) -> str:
    """素材删除影响查询（只读，确认弹窗用）：fresh（刚导入未消化）/ chained（下游已引用）。"""
    try:
        from src.services.materialize import material_delete_preview
        return _ok(**material_delete_preview(_store(), material_id))
    except Exception as e:
        return _err(e)


@mcp.tool()
def remove_material(material_id: str) -> str:
    """【User Decision·破坏性】删除素材：素材 + 其事实一起移除；下游需重做。

    先经 material_delete_preview 查看影响再确认执行（human 决策流）。
    """
    try:
        from src.services.materialize import remove_material
        return _ok(**remove_material(_store(), material_id))
    except Exception as e:
        return _err(e)


@mcp.tool()
def propose_outline(target_sec: int = 300, strategy: str | None = None) -> str:
    """大纲提案（strategy 指定 → 1 版；None → 3 版兼容；Creation Proposal 会话态承载不落盘）。"""
    try:
        from src.services.outline import propose_outlines
        from src.services.proposal import ProposalService
        proposals = propose_outlines(_store(), llm=_llm(), target_sec=target_sec,
                                     strategy=strategy)
        svc = ProposalService(_workspace_dir)
        for p in proposals:
            svc.create(p)
        return _ok(versions=[{"proposal_id": p["proposal_id"],
                              "version_label": p["payload"]["version_label"],
                              "strategy": p["payload"]["strategy"],
                              "note": p["payload"]["note"],
                              "outline": p["payload"]["outline"]} for p in proposals])
    except Exception as e:
        return _err(e)


@mcp.tool()
def select_outline(version_index: int) -> str:
    """用户确认大纲 = accept Creation Proposal → outline.json（其余同批 discarded）。"""
    try:
        from src.services.proposal import ProposalService, accept_outline_proposal
        svc = ProposalService(_workspace_dir)
        creation = [p for p in svc.get_pending()
                    if p["type"] == "creation" and p["target"].get("artifact_id") == "outline"]
        if not 0 <= version_index < len(creation):
            raise ValueError(f"index 越界: {version_index}")
        r = accept_outline_proposal(_store(), svc, creation[version_index]["proposal_id"])
        return _ok(version=r["version"])
    except Exception as e:
        return _err(e)


@mcp.tool()
def write_script() -> str:
    """大纲 → 脚本初稿（每步 narration/purpose/visual_hint/duration）。"""
    try:
        from src.services.script import write_script
        v = write_script(_store(), llm=_llm())
        return _ok(version=v)
    except Exception as e:
        return _err(e)


@mcp.tool()
def rewrite_script_step_narration(step_id: str, intent: str) -> str:
    """【候选生成 A-007】修订意图 → 候选 narration（LLM 只产候选，不落盘）。

    返回 candidate（old/new 对照）+ validation（约束检查结果）；
    候选暂存，后续 propose_revision 自动合并（proposal 承载，Change Preview 展示）。
    """
    try:
        from src.services.revision import RevisionCandidateGenerator
        result = RevisionCandidateGenerator(_store(), _llm()).generate(
            "script_step", "narration", step_id, intent)
        if "error" in result:
            return _err(RuntimeError(result["error"]))
        _candidates[(step_id, "narration")] = result
        out = {"candidate": result["candidate"].model_dump(),
               "validation": result["validation"].model_dump()}
        if "warning" in result:
            out["warning"] = result["warning"]
        return _ok(**out)
    except Exception as e:
        return _err(e)


@mcp.tool()
def propose_revision(step_id: str, field: str, value: str) -> str:
    """【两段式·propose】修订提案：影响分析 + 变更摘要；会话态承载（snapshot）。"""
    try:
        from src.core.models import RevisionProposal
        from src.services.script import propose_revision
        from src.services.proposal import ProposalService
        prop = propose_revision(_store(), step_id, field, value)
        meta = _candidates.pop((step_id, field), None)
        if meta:
            prop["payload"] = meta["candidate"].model_dump()
            prop["validation"] = meta["validation"].model_dump()
        # 数据契约校验：LLM 产出 → Proposal 边界稳定（A-007 契约先行）
        prop = RevisionProposal.model_validate(prop).model_dump()
        ProposalService(_workspace_dir).create(prop)
        return _ok(**prop, need_user_confirm=True)
    except Exception as e:
        return _err(e)


@mcp.tool()
def apply_revision(proposal_id: str) -> str:
    """【两段式·apply】Accept Revision Proposal：transition + 目标字段版本更新。

    apply 成功后自动生成 QualitySnapshot（C-020：Quality 是观察，失败不阻塞 apply）。
    """
    try:
        from src.services.proposal import ProposalService
        from src.services.script import apply_revision
        svc = ProposalService(_workspace_dir)
        prop = svc.get(proposal_id)
        if prop["type"] != "revision":
            raise ValueError(f"非修订提案: {proposal_id}")
        if prop["status"] == "accepted":
            raise ValueError(f"提案已应用: {proposal_id}")
        svc.transition(proposal_id, "accepted")
        field = prop["target"]["field"]
        v = apply_revision(_store(), prop["target"]["step_id"], field,
                           prop["payload"]["new_value"])
        try:
            from src.services.quality import evaluate
            evaluate(_store(), "script")
        except Exception:
            pass  # 观察失败不阻断 apply（Quality 非 authority）
        return _ok(version=v)
    except Exception as e:
        return _err(e)


@mcp.tool()
def reject_proposal(proposal_id: str, reason: str = "") -> str:
    """【User Decision】拒绝提案：不产生变更，可附理由（进会话上下文）。"""
    try:
        from src.services.proposal import ProposalService, reject_proposal
        svc = ProposalService(_workspace_dir)
        return _ok(**reject_proposal(svc, proposal_id, reason))
    except Exception as e:
        return _err(e)


# 候选暂存（A-007）：rewrite 产候选 → propose 合并（payload 承载）；会话级
_candidates: dict = {}

# C-037 §6（M3 Phase 4）：工具权限全量映射——Tool availability ≠
# Authority enforcement。
# human = 创作决策工具（Human only，经 UI 确认流 + server confirmed 校验 +
# MCP 客户端权限）；public = 生成/观察/执行（AI/用户可触发）。
AUTHORITY = {
    # 决策（Human only）
    "apply_revision": "human", "apply_finalize": "human", "approve_step": "human",
    "select_outline": "human", "reject_proposal": "human", "accept_scene": "human",
    "apply_scene_revision": "human", "accept_voice_identity": "human",
    "accept_voice_expression": "human", "accept_visual_direction": "human",
    # 素材决策（P1 契约：Agent 提出需求 + Human 响应）
    "resolve_material_request": "human", "upload_material": "human",
    # 素材删除（破坏性：素材 + 其事实一起移除，下游需重做）
    "remove_material": "human",
    # 知识审阅（B：排除/恢复事实，影响大纲依据）
    "review_knowledge_fact": "human",
    # 生成 / 观察 / 执行（public）
    "collect_material": "public", "create_project": "public", "open_project": "public",
    "list_projects": "public", "list_material_requests": "public",
    "material_delete_preview": "public",
    "propose_outline": "public", "write_script": "public",
    "rewrite_script_step_narration": "public", "propose_revision": "public",
    "propose_scene": "public", "propose_scene_from_plan": "public",
    "propose_scene_revision": "public",
    "propose_voice_identity": "public", "propose_voice_expression": "public",
    "propose_visual_direction": "public", "render_preview": "public",
    "propose_finalize": "public",
    "generate_audio": "public", "generate_subtitle": "public",
    "evaluate_quality": "public",
}

HUMAN_ONLY_TOOLS = {t for t, a in AUTHORITY.items() if a == "human"}


def _is_human_only(name: str) -> bool:
    return AUTHORITY.get(name) == "human"


@mcp.tool()
def propose_scene(step_id: str = "n_001") -> str:
    """【候选生成 C-027 落地】Scene 候选 → Proposal（不落资产）。

    Scene 创建治理（M3 Phase 1）：AI 只产候选，Human accept 才写 scene 资产。
    """
    try:
        from src.services.proposal import ProposalService
        from src.services.scene_plan import generate_scene_candidate
        r = generate_scene_candidate(_store(), llm=_llm(), step_id=step_id)
        svc = ProposalService(_workspace_dir)
        svc.create({"proposal_id": f"cr_scene_{step_id}", "type": "creation",
                    "target": {"artifact_id": "scene", "step_id": step_id},
                    "change_summary": f"Scene {step_id} 候选（{r['candidate']['type']}）",
                    "impact_set": ["scene", "preview"],
                    "payload": {"scene": r["candidate"], "selection": r["selection"]}})
        return json.dumps({"need_user_confirm": True,
                           "proposal_id": f"cr_scene_{step_id}",
                           "scene": r["candidate"], "selection": r["selection"]},
                          ensure_ascii=False)
    except Exception as e:
        return _err(e)


@mcp.tool()
def propose_scene_from_plan(step_id: str) -> str:
    """【M4-02 C-042 Handoff】scene_plan step → Scene Proposal（不落资产）。

    模块管线 scene_plan（生成候选）进入 M3 决策治理：确定性映射
    （system_default，无 LLM），Human accept 才写 scene 资产（C-027）。
    preset 从 config/preset.json 意图事实读取（visual_direction 快照进 payload）。
    """
    try:
        from src.models.creative_preset import CreativePreset
        from src.services.proposal import ProposalService
        from src.services.scene_handoff import \
            propose_scene_from_plan as handoff
        from src.utils.file_io import read_json
        preset = None
        preset_path = Path(_workspace_dir) / "config" / "preset.json"
        if preset_path.exists():
            preset = CreativePreset.model_validate(read_json(str(preset_path)))
        r = handoff(_store(), step_id, preset=preset)
        svc = ProposalService(_workspace_dir)
        svc.create({"proposal_id": r["proposal_id"], "type": "creation",
                    "target": {"artifact_id": "scene", "step_id": step_id},
                    "change_summary": f"Scene {step_id} handoff"
                                      f"（{r['payload']['scene']['type']}）",
                    "impact_set": ["scene", "render_manifest"],
                    "payload": r["payload"],
                    "decision_origin": "system_default"})
        return json.dumps({"need_user_confirm": True,
                           "proposal_id": r["proposal_id"],
                           "scene_id": step_id,
                           "scene": r["payload"]["scene"],
                           "visual_direction": r["payload"]["visual_direction"]},
                          ensure_ascii=False)
    except Exception as e:
        return _err(e)


@mcp.tool()
def accept_scene(proposal_id: str) -> str:
    """【Human Decision】接受 Scene Proposal → scene 资产创建（先 apply 后 transition）。

    generated_from 带 script 版本 + proposal_id 可回溯（C-035）。
    """
    try:
        from src.services.proposal import ProposalService
        from src.services.scene_plan import apply_scene
        svc = ProposalService(_workspace_dir)
        prop = svc.get(proposal_id)
        if prop["type"] != "creation" or prop["target"].get("artifact_id") != "scene":
            raise ValueError(f"非 scene 提案: {proposal_id}")
        if prop["status"] == "accepted":
            raise ValueError(f"提案已应用: {proposal_id}")
        v = apply_scene(_store(), prop["payload"]["scene"], proposal_id)
        svc.transition(proposal_id, "accepted")
        asset_id = (f"scene_{prop['payload'].get('scene_id')}"
                    if prop["payload"].get("scene_id") else "scene")
        return _ok(version=v, artifact_id=asset_id)
    except Exception as e:
        return _err(e)


@mcp.tool()
def propose_scene_revision(step_id: str, field: str, intent: str) -> str:
    """【C-032 R2/R3 落地】Scene 修订意图 → 候选 → 修订提案（不落资产）。

    支持 field: body | scene_type；单候选 + old/new 对照；
    Human apply 才更新 scene 资产（R3 受控应用）。
    """
    try:
        from src.core.models import RevisionProposal
        from src.services.proposal import ProposalService
        from src.services.revision import RevisionCandidateGenerator
        result = RevisionCandidateGenerator(_store(), _llm()).generate(
            "scene", field, step_id, intent)
        if "error" in result:
            return _err(RuntimeError(result["error"]))
        cand = result["candidate"].model_dump()
        pid = f"rev_scene_{field}_{step_id}"
        svc = ProposalService(_workspace_dir)
        svc.create({"proposal_id": pid, "type": "revision",
                    "target": {"artifact_id": "scene", "step_id": step_id,
                               "field": field},
                    "change_summary": f"Scene {step_id} {field} 修订",
                    "impact_set": ["scene", "preview"],
                    "payload": cand, "validation": result["validation"].model_dump()})
        out = {"need_user_confirm": True, "proposal_id": pid,
               "candidate": cand, "validation": result["validation"].model_dump()}
        if "warning" in result:
            out["warning"] = result["warning"]
        return _ok(**out)
    except Exception as e:
        return _err(e)


@mcp.tool()
def apply_scene_revision(proposal_id: str) -> str:
    """【Human Decision】接受 Scene 修订提案 → scene v+1（受控应用）。"""
    try:
        from src.services.proposal import ProposalService
        from src.services.scene_revision import apply_scene_revision
        svc = ProposalService(_workspace_dir)
        prop = svc.get(proposal_id)
        if prop["type"] != "revision" or prop["target"].get("artifact_id") != "scene":
            raise ValueError(f"非 scene 修订提案: {proposal_id}")
        if prop["status"] == "accepted":
            raise ValueError(f"提案已应用: {proposal_id}")
        v = apply_scene_revision(_store(), prop["target"]["step_id"],
                                 prop["target"]["field"],
                                 prop["payload"]["new_value"])
        svc.transition(proposal_id, "accepted")
        return _ok(version=v, artifact_id="scene")
    except Exception as e:
        return _err(e)


@mcp.tool()
def approve_step(step_id: str) -> str:
    """【User Decision】step 状态转移 draft → approved（当前指针写，不产生新版本）。"""
    try:
        from src.services.script import approve_step
        return _ok(**approve_step(_store(), step_id))
    except Exception as e:
        return _err(e)


@mcp.tool()
def generate_audio(step_id: str = "n_001") -> str:
    """【生产】ScriptStep → audio 资产（TTS + 版本化 + generated_from script）。

    Storyboard → Media Artifact 第一条生产链（M2 Commit 3）。
    """
    try:
        from src.services.audio import generate_audio
        return _ok(**generate_audio(_store(), step_id, tts=_tts()))
    except Exception as e:
        return _err(e)


@mcp.tool()
def generate_subtitle(step_id: str = "n_001") -> str:
    """【生产】audio 资产 → subtitle 资产（SentenceBoundary 唯一时间源，M2 Commit 4）。

    C-026：subtitle generated_from audio——TTS 边界是时间源，不是 script narration；
    纯格式转换（编号 + SRT 时间），无 LLM / 断句 / 重切。
    """
    try:
        from src.services.subtitle import generate_subtitle
        return _ok(**generate_subtitle(_store(), step_id))
    except Exception as e:
        return _err(e)


@mcp.tool()
def evaluate_quality(artifact_id: str = "script") -> str:
    """【观察】QualitySnapshot：对资产当前版本跑确定性约束检查。

    Quality 只回答"系统观察到了什么"（warnings），不回答"系统应该怎么决定"——
    无 score / level / blocking（C-020）；Human Approval 是唯一裁决。
    """
    try:
        from src.services.quality import evaluate
        snap = evaluate(_store(), artifact_id)
        return _ok(snapshot_id=snap["snapshot_id"], belongs_to=snap["belongs_to"],
                   warning_count=len(snap["warnings"]), warnings=snap["warnings"])
    except Exception as e:
        return _err(e)


@mcp.tool()
def propose_voice_identity() -> str:
    """【候选生成 C-031】Voice Identity 候选（3 声音身份，只读不落盘）。"""
    try:
        from src.services.proposal import ProposalService
        from src.services.voice import propose_voice_identity
        candidates = propose_voice_identity(_store())
        ProposalService(_workspace_dir).create({
            "proposal_id": "cr_voice_identity", "type": "creation",
            "target": {"artifact_id": "voice_identity"},
            "change_summary": "选择声音身份（人设/情绪/专业感）",
            "impact_set": ["audio"],
            "decision_origin": "human",
            "payload": {"candidates": candidates}})
        return _ok(need_user_confirm=True, proposal_id="cr_voice_identity",
                   candidates=candidates)
    except Exception as e:
        return _err(e)


@mcp.tool()
def accept_voice_identity(proposal_id: str, voice_id: str) -> str:
    """【Human Decision】确认声音身份 → voice_identity 资产（decision_origin=human）。"""
    try:
        from src.services.proposal import ProposalService
        from src.services.voice import apply_voice_identity
        svc = ProposalService(_workspace_dir)
        prop = svc.get(proposal_id)
        if prop["type"] != "creation" or prop["target"].get("artifact_id") != "voice_identity":
            raise ValueError(f"非 voice identity 提案: {proposal_id}")
        if prop["status"] == "accepted":
            raise ValueError(f"提案已应用: {proposal_id}")
        v = apply_voice_identity(_store(), voice_id)
        svc.transition(proposal_id, "accepted")
        return _ok(version=v, artifact_id="voice_identity")
    except Exception as e:
        return _err(e)


@mcp.tool()
def propose_voice_expression(step_id: str = "n_001") -> str:
    """【候选生成 C-031】Voice Expression（Unit 情绪覆盖）候选——须已有 identity。"""
    try:
        from src.services.proposal import ProposalService
        from src.services.voice import propose_voice_expression
        candidates = propose_voice_expression(_store(), step_id)
        pid = f"cr_voice_expression_{step_id}"
        ProposalService(_workspace_dir).create({
            "proposal_id": pid, "type": "creation",
            "target": {"artifact_id": "voice_identity", "step_id": step_id},
            "change_summary": f"Step {step_id} 声音情绪覆盖",
            "impact_set": ["audio"],
            "decision_origin": "human",
            "payload": {"candidates": candidates}})
        return _ok(need_user_confirm=True, proposal_id=pid, candidates=candidates)
    except Exception as e:
        return _err(e)


@mcp.tool()
def accept_voice_expression(proposal_id: str, emotion: str) -> str:
    """【Human Decision】确认情绪覆盖 → voice_identity expressions[step_id] 更新。"""
    try:
        from src.services.proposal import ProposalService
        from src.services.voice import apply_voice_expression
        svc = ProposalService(_workspace_dir)
        prop = svc.get(proposal_id)
        if prop["type"] != "creation" or prop["target"].get("artifact_id") != "voice_identity":
            raise ValueError(f"非 voice expression 提案: {proposal_id}")
        if prop["status"] == "accepted":
            raise ValueError(f"提案已应用: {proposal_id}")
        v = apply_voice_expression(_store(), prop["target"]["step_id"], emotion)
        svc.transition(proposal_id, "accepted")
        return _ok(version=v, artifact_id="voice_identity")
    except Exception as e:
        return _err(e)


@mcp.tool()
def propose_visual_direction() -> str:
    """【候选生成 C-031】Visual Direction 候选（4 风格）——C-036 锚点校验。"""
    try:
        from src.services.proposal import ProposalService
        from src.services.visual import propose_visual_direction
        candidates = propose_visual_direction(_store())  # scene 未确认 → 拒绝
        ProposalService(_workspace_dir).create({
            "proposal_id": "cr_visual_direction", "type": "creation",
            "target": {"artifact_id": "visual_direction"},
            "change_summary": "选择视觉方向（风格表达）",
            "impact_set": ["scene", "preview"],
            "decision_origin": "human",
            "payload": {"candidates": candidates}})
        return _ok(need_user_confirm=True, proposal_id="cr_visual_direction",
                   candidates=candidates)
    except Exception as e:
        return _err(e)


@mcp.tool()
def accept_visual_direction(proposal_id: str, style: str) -> str:
    """【Human Decision】确认视觉方向 → visual_direction 资产。"""
    try:
        from src.services.proposal import ProposalService
        from src.services.visual import apply_visual_direction
        svc = ProposalService(_workspace_dir)
        prop = svc.get(proposal_id)
        if prop["type"] != "creation" or prop["target"].get("artifact_id") != "visual_direction":
            raise ValueError(f"非 visual direction 提案: {proposal_id}")
        if prop["status"] == "accepted":
            raise ValueError(f"提案已应用: {proposal_id}")
        v = apply_visual_direction(_store(), style)
        svc.transition(proposal_id, "accepted")
        return _ok(version=v, artifact_id="visual_direction")
    except Exception as e:
        return _err(e)


@mcp.tool()
def render_preview(step_id: str = "n_001") -> str:
    """Scene IR → HTML 预览（写入 preview 资产，依赖边带版本）。"""
    try:
        scene = _store().read("scene")
        if not scene:
            raise RuntimeError("scene 不存在，先 propose_scene 并确认")
        out = HtmlRenderer().render(scene["content"], context={"step_id": step_id})
        v = _store().write("preview", out["content"],
                           generated_from=[{"artifact": "scene",
                                            "version": _store().current_version("scene")}])
        return _ok(version=v, artifact_id=out["artifact_id"])
    except Exception as e:
        return _err(e)


@mcp.tool()
def propose_finalize() -> str:
    """【高风险·两段式 propose】出片方案，等待确认（Proposal 承载，E-001 不落资产）。

    finalize 提案走 ProposalService（Human Approval 机制，C-020）；
    只读当前资产版本清单，不修改任何 artifact。
    """
    try:
        from src.services.finalize import dependencies
        from src.services.proposal import ProposalService
        store = _store()
        mat = store.read("material")
        title = mat["content"]["title"] if mat else "?"
        deps = dependencies(store)
        summary = f"将基于《{title}》锁定当前资产版本并导出最终产物（{len(deps)} 项依赖）"
        svc = ProposalService(_workspace_dir)
        svc.create({"proposal_id": "finalize_project", "type": "creation",
                    "target": {"artifact_id": "final"},
                    "change_summary": summary,
                    "impact_set": [d["artifact"] for d in deps],
                    "payload": {"title": title, "dependencies": deps}})
        return json.dumps({"need_user_confirm": True, "proposal_id": "finalize_project",
                           "summary": summary, "risk": "high", "dependencies": deps},
                          ensure_ascii=False)
    except Exception as e:
        return _err(e)


@mcp.tool()
def apply_finalize(proposal_id: str = "finalize_project") -> str:
    """【高风险·两段式 apply】确认后创建 final 资产（版本化注册 + manifest 文件）。

    先执行领域 apply（失败不落盘、不 transition——E-005），成功后再 accepted；
    Artifact State 只有 draft|approved，失败属 Task/System 层 error。
    """
    try:
        from src.services.finalize import apply_finalize
        from src.services.proposal import ProposalService
        svc = ProposalService(_workspace_dir)
        prop = svc.get(proposal_id)
        if prop["type"] != "creation" or prop["target"].get("artifact_id") != "final":
            raise ValueError(f"非 finalize 提案: {proposal_id}")
        if prop["status"] == "accepted":
            raise ValueError(f"提案已应用: {proposal_id}")
        r = apply_finalize(_store())  # 失败 → raise → 无资产落盘、无状态污染
        svc.transition(proposal_id, "accepted")
        return _ok(**r)
    except Exception as e:
        return _err(e)


if __name__ == "__main__":
    mcp.run()
