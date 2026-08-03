# M1 Freeze Audit（收口审计）— 2026-08-03

> 目标：确认 **规格 → 实现 → UI 行为** 三者闭环，输出 M1 Feature Complete 判定。
> 方法：规格条款 × 代码实现 × 浏览器行为三点核对。证据：248 测试全过 + verify 模板 E2E + 浏览器真实 LLM 修订闭环（A-007）。
> 范围：本审计不新增功能，只收口。审计产出 → Spec-ChangeLog C-018/019/020 登记。

---

## A. 规格一致性审计（Spec Compliance）

| 领域 | 结论 | 证据 / 缺口 |
|------|------|------|
| Revision Flow | ✅ 闭环 | Request → Candidate → Proposal → Preview → Apply → Version（A-007）；浏览器真实 LLM 验证 + Revision Cost 断言 |
| Approval | ⚠️ 部分闭环 | 修订两段式 + 出片两段式 ✅；MaterialRequest 三动作未接线（P1）；**step approve 无 MCP 工具**，GUI Approve 为本地 demo |
| Runtime Entity | ⚠️ 边界参差 | Proposal ✅（契约模型 + 运行时校验）；MaterialRequest / Session Snapshot / QualitySnapshot 均 spec-only（见 G / 缺口清单） |
| UI Projection | ✅ 合规 | /api/state 只读派生；stale 服务端计算（索引缓存），UI 不自行计算；UI 展示层状态 ≠ 资产权威状态（A-004） |
| Action Boundary | ⚠️ 见 E 矩阵 | 生产动作直通符合 Workflow 4.1（P2/P3 产候选）；决策动作已门禁；缺口：step approve、material 三动作 |

### 审计发现（缺口清单）

| # | 发现 | 处置 |
|---|------|------|
| G-01 | MaterialRequest（5.2）spec 完备但零消费端：GUI 卡片静态、asset_requirements 投影未渲染、resolve_material 未暴露 | ✅ 已处置（P1：三动作落盘 + /api/upload + GUI 消费投影） |
| G-02 | step approve 无工具：StepCard 的 [Approve] 是本地事件；ArtifactStore.approve 存在但未暴露 | ✅ 已处置（P1：approve_step 工具 + GUI 接线；步骤级状态转移不 bump 版本） |
| G-03 | Session Snapshot（5.4）spec-only：当前会话态 = 内存 dict（_pending/_candidates）；session/snapshot.json 无实现，服务器重启丢失 | M1 接受（会话级语义本就不落盘）；完整恢复体验 M2（C-009 已标注） |
| G-04 | QualitySnapshot（5.5）spec-only，代码零实现 | Implementation Deferred → M2（见 G 节） |
| G-05 | GUI Overview 的 ProposalCard（大纲）为静态 demo，未消费真实 propose_outline 结果 | P3 outline 批准流（Creation/Revision 共享 UI 再评估） |

---

## B. C-018：Candidate ≠ Proposal（登记 Spec-ChangeLog）

| 实体 | 生命周期 | 持久性 |
|------|------|------|
| RevisionCandidate | 生成态 | 临时（会话内） |
| Proposal | 决策态 | 可审计（pending_proposals） |
| Applied Revision | 资产版本 | 永久（versions/ 不可变） |

```
LLM output → Candidate →（user-visible）→ Proposal →（approval）→ Artifact Version
```

禁止：

```
LLM output → Artifact
```

影响未来：Scene Revision / Voice Revision / Visual Revision 复用同一边界。

---

## C. Revision Context v1 冻结（Revision Candidate 输入边界）

```text
required:
- current narration
- step purpose（intent + key_message）
- visual intent（visual_hint）
- referenced facts（相关事实，按术语交集检索，≤5 条）

optional:
- adjacent step summary（只读，M1 未启用）

excluded:
- entire script / user history / previous rejected candidates / hidden reasoning
```

当前实现已符合（src/services/revision.py）；未来多轮 Agent 不得向此列表追加上下文。

---

## D. Quality Vocabulary v1（语义统一）

| 名称 | 含义 | 自动化程度 |
|------|------|------|
| constraint_check | 规则约束检查（实体/数字/长度/风格） | 确定性 / 半确定 |
| fact_verification | 事实验证（语义级） | 独立能力，M1 不虚假自动化 |
| human_approval | 人工确认 | 最终裁决 |

**Revision Validator 属于 constraint_check，不是 fact_verification。**
`source_constraint=checked` 语义 = 约束已参与生成与保守校验；禁止未来演化成 `fact_check=true`。

---

## E. Action Gate Matrix（P0 重点产出）

### 原则

```
Agent 可以执行生产动作（生成候选/草稿/派生产物）
Agent 不可以替用户提交创作决策（select / apply / approve / confirm）
```

### 矩阵

| Action | 是否需要 Proposal | 类型 | 现状 |
|--------|------|------|------|
| collect_material | ❌ | Agent 生产（素材采集，用户后审阅） | ✅ 直通 |
| propose_outline | ✅（本身是提案） | 提案生成 | ✅ |
| select_outline | ✅ | User Decision（创建决策确认） | ✅ |
| write_script | ❌ | Agent 生产（Step Review 审阅） | ✅ 直通 |
| rewrite_script_step_narration | ❌（候选生成，不落盘，C-018） | Agent 生产 | ✅ |
| propose_revision | ✅（提案创建，need_user_confirm） | 提案 | ✅ |
| apply_revision | ✅（版本变化） | User Decision | ✅ |
| plan_scene | ❌ | Agent 生产（Scene Preview 审阅） | ✅ 直通 |
| render_preview | ❌ | 派生产物 | ✅ |
| propose_finalize / apply_finalize | ✅（高风险两段式） | User Decision | ✅ |
| resolve_material（upload/ai/skip） | ✅（upload 必须确认；ai 默认可用；skip 保持 open） | User Decision | ⚠️ 未接线（P1） |
| approve_step（缺失） | ✅（status → approved） | User Decision | ❌ 无工具（P1 补） |

### 核对结论

- **修订链路无 bypass**：值写入必经 propose → apply（禁止项已入 UI-Interaction 5.1）
- 生产动作直通 = Workflow 4.1 P2/P3 语义（产候选不落用户决策），非绕过
- 缺口集中在 User Decision 层的未接线（resolve_material / approve_step）→ P1

---

## F. MaterialRequest Consumer Contract v1（P1 前置冻结）

### Runtime Projection（消费端输入，派生自 3.3）

```json
{
  "request_id": "mr_001",
  "target": "scene_003",
  "asset_id": "architecture_diagram",
  "description": "需要展示权限模式架构",
  "status": "requested",
  "actions": ["upload", "ai", "skip"]
}
```

- M1 消费端补派生字段：`request_id`（asset_id 派生）、`target`（referenced_by[0]）、`actions`（常量三动作）
- 现状：materialize.asset_requirements 输出 asset_id/description/status/referenced_by → P1 补 3 字段

### UI 映射

```
MaterialRequestCard
├── Display: description / target / status
├── [上传素材]  → upload  → 必须确认（对话框）→ resolve_material(upload) → resolved
├── [提供示意]  → ai      → 默认可用 → resolve_material(ai) → resolved
└── [跳过]     → skip    → 占位符渲染 → resolve_material(skip) → open（保持）
```

### 动作链（禁止绕过）

```
Button → Workflow Action → MCP Tool（resolve_material）→ Runtime Transition
```

---

## G. QualitySnapshot 判定

```
QualitySnapshot（5.5）:
  Specification Ready ✅（schema / 不可变追加 / QualityIssue 无生命周期已定义）
  Implementation Deferred ✅
  Target: M2
```

理由：属 Validation / Release Gate / Revision Quality Loop，非 M1 核心闭环；M1 强制实现会被质量系统拖入。

---

## H. RevisionCandidate 实体决策

```
M1：保持 Proposal 内嵌字段（candidate{old_value, new_value} + validation）
M2+：出现 多候选比较 / A/B 选择 / 候选池 / 自动排序 时升级为独立实体
```

现在不升级。

---

## M1 Feature Complete Verdict

### 必须通过项（审计判定）

| 项 | 判定 |
|------|------|
| Revision Flow 闭环 | ✅（A-007 浏览器验证） |
| Approval Flow（修订 + 出片两段式） | ✅ |
| Step Review 修改闭环 | ✅（意图 → 候选 → 预览 → 确认 → 版本） |
| Runtime Version 生成 | ✅（script v2→v3 实测） |
| Overview 状态投影 | ✅（资产/stale/事件真实投影；MaterialRequest 卡片除外，见 G-01） |
| Action Gate 无 bypass | ✅（修订链路；生产直通符合 Workflow 4.1） |
| MaterialRequest 契约冻结 | ✅（本审计 F 节） |

**结论：M1 核心闭环 Feature Complete 条件成立。**

### RC 前收尾清单（非核心闭环缺口，按序）

1. ✅ P1 素材三动作（resolve_material_request 暴露 + GUI 消费 F 节契约 + approve_step 接线，G-01/G-02）— 已完成（2026-08-03，见 Implementation-Alignment C-016/C-017）
2. ✅ P2 新建项目 + 项目切换（Project Lifecycle Entry，G 无对应——Application Shell 补齐；见 Implementation-Alignment C-019/C-020）
3. ✅ P3 Proposal Flow Alignment（Creation/Revision 共享 Proposal 实体、select_outline = accept Creation Proposal、G-06 恢复投影、C-021/C-022 登记；见 docs/Proposal-Flow-Audit.md）

**RC 前收尾清单全部完成——M1 进入 Release Candidate 评估阶段。**

### 延期项（标注，不进 RC 判定）

- QualitySnapshot 实现 → M2（G-04）
- Session Snapshot 持久化 / 完整恢复体验 → M2（G-03，C-009 已标注）
- Candidate Pool / 多候选比较 → M2+（H 节）
- Timeline / 素材搜索 Agent / 自动生成图片 → M2/M3

---

## 审计登记

- Spec-ChangeLog C-018：Candidate ≠ Proposal（B 节）
- Spec-ChangeLog C-019：Revision Context v1 冻结（C 节）
- Spec-ChangeLog C-020：Quality Vocabulary v1（D 节）
