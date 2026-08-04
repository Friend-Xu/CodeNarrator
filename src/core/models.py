"""IR 模型（Artifact 层，无业务）— 对齐方案书第七章 / Runtime-State v2.3.1。

Script 是第一公民：步 = 最小创作单元（narration + purpose + visual_hint + duration + audio 指针）。
Proposal 系列为 Runtime Entity（A-007）：会话态，不落盘。
"""

from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

INTENTS = ("explain", "compare", "show_impl", "show_relation", "show_evolution", "recap")
INTENT_PATTERN = "^(" + "|".join(INTENTS) + ")$"


class Material(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str | None = None  # 池内稳定 id（mat_001…）；旧单文档迁移时缺省
    title: str
    source_type: str  # file | dir | github | url
    source: str  # source_reference（URL/文件名）；禁止本地工程路径（C-038 provenance 边界）
    size_chars: int | None = None
    file_count: int | None = None
    files: list[str] = Field(default_factory=list)
    collected_at: str | None = None  # C-038：收集时间（source metadata）
    # 知识提取状态（2026-08-04）：失败不写占位事实 → 状态显式可见 + 可重试
    extraction: str = "pending"  # pending | done | failed
    extraction_error: str = ""   # failed 原因（显示给用户）
    head: str = ""               # LLM 上下文快照（重试用，无需重新下载/读取）


class MaterialPool(BaseModel):
    """素材池（UserWorkflow 5）：material 资产内容 = materials 列表，收集追加不覆盖。

    任何一次收集都会让 material 版本 +1 → 知识重提取 → 下游 stale（C-036）。
    空池合法（素材删光 = 回到未收集状态）。
    """

    model_config = ConfigDict(extra="forbid")

    materials: list[Material] = Field(default_factory=list)


class Fact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    statement: str
    source_ref: str  # 源引用：素材内段落/出处（防编造），素材级归属见 material_id
    material_id: str | None = None  # 素材池 id（mat_00X）：删除素材时精确清除其事实；旧事实缺省
    confidence: float = Field(default=1.0, ge=0, le=1)


class Knowledge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    facts: list[Fact] = Field(default_factory=list)
    terms: dict[str, str] = Field(default_factory=dict)  # 术语表
    excluded_ids: list[str] = Field(default_factory=list)  # B 轻量审阅：人排除的事实不进大纲


class OutlineChapter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    purpose: str  # 本章观众将获得（叙事角色自由文本，不枚举——节拍约束非内容约束）
    duration_sec: int = Field(ge=1, le=3600)
    fact_refs: list[str] = Field(default_factory=list)  # c 溯源：本章依据的知识事实编号（防编造链）


class Outline(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    total_duration_sec: int = Field(ge=1, le=3600)
    chapters: list[OutlineChapter] = Field(min_length=1)
    hook: str = ""  # 开场钩子（LLM 产物；模板降级/旧资产为空）
    contrarian: str = ""  # 反直觉点（同上）


class StepPurpose(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intent: str = Field(pattern=INTENT_PATTERN)  # 6 词封闭表，非自由文本
    key_message: str
    audience_need: str | None = None  # M1 保留 schema（nullable），M2 启用


class ScriptStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str  # n_001
    purpose: StepPurpose
    narration: str = Field(min_length=1)
    duration_sec: int = Field(ge=1, le=600)
    visual_hint: str = ""
    fact_refs: list[str] = []  # A-009：步 → 知识事实引用（防编造链，默认空兼容旧资产）
    audio: dict | None = None  # {"artifact_id": "audio_n_001"} — 派生资产指针，不带版本


class Chapter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    purpose: str
    duration_sec: int
    steps: list[ScriptStep] = Field(min_length=1)


class Script(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    series_id: str = ""  # 系列预留
    chapters: list[Chapter] = Field(min_length=1)


# ── Runtime Entity（A-007）：Revision Proposal 契约，会话态不落盘 ──────────


class RevisionValidation(BaseModel):
    """约束检查结果（语义分级：确定性 pass/fail；style 半确定 warn；source 仅 checked）。

    不虚假自动化 NO_INVENTED_CONTENT：source_constraint 恒为 "checked"
    （prompt 级约束已应用），语义真实性由人审兜底。
    """

    model_config = ConfigDict(extra="forbid")

    entity_integrity: Literal["pass", "fail"]
    numeric_integrity: Literal["pass", "fail"]
    length_check: Literal["pass", "fail"]
    style_check: Literal["pass", "warn"]
    source_constraint: Literal["checked"] = "checked"


class RevisionCandidate(BaseModel):
    """生成阶段候选（C-018：Candidate ≠ Proposal）——rewrite 工具输出，不随提案承载。"""

    model_config = ConfigDict(extra="forbid")

    old_value: str
    new_value: str


class RevisionTarget(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_id: str  # 资产类型（如 script）；step 是嵌套资产，定位键是 step_id
    step_id: str
    field: str


class RevisionProposal(BaseModel):
    """Proposal 统一模型（C-021/C-022）：creation/revision 共用。

    payload = 审批载体内容（creation: 大纲内容；revision: {old_value, new_value}），
    不叫 candidate（防 candidate.status 式污染）；validation 为同级约束检查结果。
    """

    model_config = ConfigDict(extra="forbid")

    proposal_id: str
    type: Literal["creation", "revision"] = "revision"
    target: RevisionTarget
    change_summary: str
    impact_set: list[str] = Field(default_factory=list)
    payload: dict | None = None
    validation: RevisionValidation | None = None
    status: Literal["created", "proposed", "accepted", "rejected", "discarded"] = "proposed"


# ── Runtime Entity（M2 Commit 5）：QualitySnapshot 契约（observation 非 authority）──


class QualityCheck(BaseModel):
    """确定性约束检查项（C-020 constraint_check 层；fact_verification 是独立能力）。"""

    model_config = ConfigDict(extra="forbid")

    type: str  # length_check / style_check / entity_integrity / constraint_check
    result: Literal["pass", "warn", "fail", "checked"]
    detail: str | None = None


class QualitySnapshot(BaseModel):
    """QualitySnapshot（C-020/M2-Quality-Layer-Spec §2）：Runtime Entity。

    belongs_to {artifact_id, artifact_version} 绑定不可变版本；快照不可变仅追加；
    只回答"系统观察到了什么"，不回答"系统应该怎么决定"（无 score/level/blocking）。
    """

    model_config = ConfigDict(extra="forbid")

    snapshot_id: str
    belongs_to: dict  # {artifact_id, artifact_version}（字段名对齐 M1 契约）
    policy: str = "constraint_check"
    checked_at: str  # ISO 8601
    checks: list[QualityCheck]
    warnings: list[str] = Field(default_factory=list)  # fail/warn 的 human-readable 汇总
