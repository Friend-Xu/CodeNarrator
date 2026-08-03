# M3 Architecture Framework — Decision Governance 组合运行模型

> 2026-08-04 | 定位：M3 Decision Governance 的**组合运行模型**——不是 ChangeLog
> （单点登记）、不是 ADR 集合（为什么决定）、不是实现规格（how to build）
> 本文承载：C-027~C-037 冻结规则**如何共同运行**的完整视图。
> 全部内容来自已冻结裁决 + 实现证据（M3-Freeze-Review 核销），无新设计。

---

## 1. Purpose

M3 的产物不是 Proposal UI，而是一条**以后不会被 Agent 破坏的创作权力边界**：

```
AI can participate in production,
but cannot own decision authority without authorization.
```

本文是这条边界的运行模型——把 C-027~C-037 组装成四层视图：
治理模型 → 决策生命周期 → 依赖模型 → 权威模型 → 运行时约束 → M4 接口。

## 2. Governance Model

### 2.1 Proposal as Decision Container（C-034/C-030）

Proposal 是**唯一决策容器**（C-021 保持）：

```
decision_origin:  human | system_default | rule   （决策来源，C-030）
significance:     high | medium | low              （变化大小，C-033）
execution_policy: require_review | auto_apply | history_only （流程状态，C-034）
status:           proposed | accepted | rejected   （生命周期）
```

- Execution Only 的生产（subtitle 切割 / TTS 渲染 / 编码）不产生 Proposal
- Batch / Review Queue / Decision History 都是**投影**，不是实体（C-034）
- 决策记录落 `session/decision_log.jsonl`（append-only ledger，C-035）

### 2.2 Artifact as Confirmation Boundary（C-036 Rule 4）

**Artifact Version 是唯一跨阶段确认边界**：

```
Proposal → Human Decision → Artifact Version → next Proposal input
```

- Proposal 只能消费 confirmed artifact（C-036 Rule 1）
- 生成记录经 `generated_from.proposal_id` 回溯决策（C-030/035）
- Artifact 外壳零决策字段（C-010 保持——origin 经派生查询层）

## 3. Decision Lifecycle

```
Generate（AI 产候选，不落盘）
    ↓
Proposal（唯一容器，字段规范化）
    ↓
Review（三区域投影：Required / Suggested / History，C-029/034）
    ↓
Apply（Human 确认后执行——confirmed 校验，C-037）
    ↓
Artifact Version（确认边界，C-036 Rule 4）
```

### 门槛（C-027 Proposal Boundary Rule）

```
AI output enters Proposal iff:
A) 改变 Storyboard 创作语义（内容/表达/视觉/声音/结构）
AND B) Human 在物化前可持有偏好（A/B 选项存在）
```

例外（C-028 Closed）：`Initial generation may bypass Proposal when a
validated correction path exists.`（narration 初稿）

### 降级条件（C-032 Correction Capability Contract）

`Correction Path Exists` 是 System Applied 的**必要条件**（R1~R5：
Targetable / Candidate / Two-phase / Propagation / Reviewable），
不是自动授权——降级是设计期裁决，运行时 diff 不得改变所有权（C-033 Rule 5）。

## 4. Dependency Model（C-036）

### 星型 + 单链（语义归属，非执行顺序）

```
Confirmed Storyboard Unit
    ├── Scene Proposal ──→ Visual Direction Proposal（依赖 confirmed scene）
    └── Voice Proposal（并行——语义来源是 narration）
```

### consumes 锚点

```
Proposal.consumes: [{artifact, version}]    （输入锚点，复用 C-010 结构）
锚点过期 = 单跳版本比较 → proposal.input_stale（无级联失效）
```

### 三条禁止

- Proposal→Proposal 依赖（Rule 2——依赖终止于 Artifact Version，天然无环）
- blocked Proposal（RC-4——等待依赖属 Generation Scheduler，非 Proposal 生命周期）
- 候选持久化（Rule 3——Candidate 是 transient，不落依赖图）

## 5. Authority Model（C-037）

### 五类行为

```
权力行为：Generation / Execution / Decision
中性行为：Observation / Analysis

AI:      Observation + Analysis + Generation
Runtime: Execution（under policy）
Human:   Decision
```

### 四句 invariant（审计检查点）

```
Observation does not mutate.
Analysis does not decide.
Generation does not approve.
Execution does not own intent.
```

### 工具映射（C-037 §6）

```
Tool availability ≠ Authority enforcement.
human:  apply_* / approve_step / select_outline / reject_proposal /
        accept_* / resolve_material_request / upload_material（confirmed 校验）
public: propose_* / generate_* / evaluate_quality / render_preview / 素材收集
```

## 6. Runtime Constraints

```
- No pending dependency：Proposal 创建前验证 consumes 锚点 confirmed（RC-2）
  ——Visual 未确认 Scene 时拒绝产出（unconfirmed_dependency）
- No AI self-approve：human 工具必须经确认流（HTTP confirmed 校验 +
  MCP 客户端权限），AI 无法自建提案再自 apply
- No hidden mutation：规则拒绝 ≠ AI 拒绝（确定性校验拦截）；
  候选不持久化；Proposal 不隐式继承（Rejected → 重生成必须经新候选）
```

## 7. M4 Interface Contract

M4 Render Pipeline 消费**已确认决策状态**：

```
Confirmed Decision State（M3 产物）
    Scene Artifact（经 Proposal 确认 + 修订路径）
    Voice Identity / Expression（Human 选择）
    Visual Direction（Human 选择）
    Narration（初稿 System Applied + A-007 修订）
        ↓
Render Manifest（版本化，generated_from 带版本——C-010 契约）
        ↓
Media Generation → Final Artifact（M2 Commit 6 已注册 final 资产）
```

约定：

- Render 的输入必须是 confirmed artifact（C-036 Rule 1 延续）
- final 资产依赖边带版本（E-003 保持）——决策变更 → 依赖边版本差 → stale
- M4 不引入新的决策容器（Proposal 仍是唯一决策模型）

---

*本文是组合运行模型：规则原文见 Spec-ChangeLog C-027~C-037（决策）、
M3-Review-02-Decision-Framework.md（Review-02 详细）、M3-Implementation-Spec.md
（Phase 1~4 实现）。M4 设计经 Spec-ChangeLog 登记（C-038 起）。*
