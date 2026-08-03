# M1 Release Candidate Report

```
M1 Release Candidate Report

Version: v2.3 M1
Commit: ca0e0de (P3 Proposal Flow Alignment) + 后续 RC 审计产物
Scope: Creator Workspace M1（素材 → 大纲 → 脚本 → 场景 → 预览 + 修订/批准闭环）

Freeze Level: Hard Freeze Candidate

Validation Mode:
- Template Regression（259 tests + verify 模板模式）
- Live LLM Verification（DeepSeek V4 真实链路）

Decision: 见第 6 节（Go/No-Go 判定建议，最终裁决权在用户）
```

---

## 0. Scope

M1 = Creator Workspace 语义创作闭环。范围边界（C-023）：

- **在内**：Storyboard 单元创作（Step/Scene）、素材需求闭环、大纲/修订 Proposal 生命周期、版本管理、三视图投影
- **在外**：Media Timeline（渲染层投影）、QualitySnapshot、完整 Session 恢复、Agent 规划、多轨组合

---

## 1. Feature Complete Matrix

| 能力 | 状态 | 证据 |
|------|------|------|
| Revision Flow（意图→候选→Proposal→预览→确认→版本） | ✅ | A-007 浏览器真实 LLM 闭环 + 契约测试 |
| Approval Flow（修订 + 出片两段式 + accept/reject） | ✅ | P1/P3 单测 + 浏览器验收 |
| MaterialRequest 消费闭环（upload/reference/skip 持久化） | ✅ | P1 Case 1-3 浏览器验证 |
| Step Review 修改闭环 + approve_step | ✅ | P1 Case 3（版本不变 + 无假失效） |
| Runtime Version + stale 传播 | ✅ | Revision Cost 断言 + outline 变更→script stale 实测 |
| Overview 状态投影（资产/stale/事件/MaterialRequest/Proposal） | ✅ | P1/P3 浏览器验证 |
| Project Lifecycle（create/open/list + Bootstrap） | ✅ | P2 Case 1-3 浏览器验证 |
| Proposal 生命周期（creation/revision 共享 + Session 承载 + 刷新恢复） | ✅ | P3 Case 4 浏览器验证 |
| UI 三视图架构（Overview/Step Review/Scene Preview） | ✅ | UI-Interaction 对齐 |
| 无 bypass（Generation Boundary Matrix，见 4.2） | ✅ | 全链路审计 |

---

## 2. Golden Path Verification

### 2.1 模板确定性回归

`verify` 模板模式（E2E_TEMPLATE）：✅ 通过（259 tests + 端到端验收）

```
collect_material → propose_outline(3版) → select_outline(accept) → write_script
→ plan_scene ×3 → render_preview ×3 → rewrite_script_step_narration
→ propose_revision → apply_revision → Revision Cost 断言（只更新 script/scene/preview）
```

### 2.2 真实 LLM 验证（DeepSeek V4）

`verify --live`：✅ 通过（exit 0，2026-08-03）

- facts=10（facts 提取 max_tokens 1000→2000 修复后；此前 JSON 截断走 fallback）
- 全链路：collect → 3 版大纲 → script v1 → scene/preview ×3 → 真实候选修订 → apply → Revision Cost
- 三指标：Coverage 100% / Stability 3/3 / Exception Rate 11
- Revision Cost：只更新 script/scene/preview，其余资产版本不变

**RC 抓到的两个问题（已修复）**：
1. e2e 断言模式泄漏：模板模式断言（候选=原文）在 live 下必然失败 → 按 `E2E_TEMPLATE` 分支 + 模式无关断言（payload 与候选一致性）
2. facts 提取 JSON 截断（max_tokens=1000 偏小）→ 2000，live 提取 10 条事实（此前 fallback 仅 1 条）

### 2.3 浏览器走查记录（P1/P2/P3 验证合成）

| 路径 | 验证 |
|------|------|
| Create Project → Bootstrap 骨架 → 自动切换 | ✅ P2 Case 1 |
| 重复创建 → ErrorOccurred 不覆盖 | ✅ P2 Case 3 |
| MaterialRequest 三动作 → 刷新状态保持 | ✅ P1 Case 1/2 |
| 大纲提案生成 → 刷新恢复 → accept → outline v+1 + 其余 discarded | ✅ P3 Case 4 |
| 修订意图 → 真实候选 → ChangePreview → apply → 版本 +1 | ✅ A-007 浏览器验证 |
| approve_step → 仅该步 approved、版本不变、无假失效 | ✅ P1 Case 3 |
| 项目切换 → 状态恢复（资产版本/MaterialRequest） | ✅ P2 Case 2 |

### 2.4 State Transition Map

#### A. Artifact Transition（什么动作产生版本）

| Action | Artifact | Version | 门禁 |
|--------|----------|---------|------|
| accept outline | outline | v1（首次）/ v+1 | Proposal accept |
| apply revision | script | v+1 | Proposal accept |
| write_script（Agent 生产） | script | v1 | 无（Step Review 审阅） |
| plan_scene（Agent 生产） | scene | v1/v+1 | 无（Scene Preview 观察） |
| render_preview（派生） | preview | v+1 | 无（派生） |
| approve_step | script（step.status） | **不变**（4.1 对齐） | User Decision |
| upload material | 无（assets/ 文件） | no | resolve_material_request |
| reject proposal | 无 | no | User Decision |

#### B. Runtime Entity Transition（哪些只存在 Runtime）

| Entity | Lifecycle | 承载 |
|--------|-----------|------|
| Proposal（creation/revision 共享） | created → proposed → accepted/rejected → discarded | session/snapshot.json |
| MaterialRequest | open → resolved / skipped | session/material_requests.json |
| SessionSnapshot | active → saved（pending_proposals） | session/snapshot.json |
| QualitySnapshot | **deferred（M2）** | — |

#### C. Event Projection（用户看到什么）

```
ProposalCreated      → ProposalCard / ChangePreview 打开
VersionCreated       → 资产卡片版本刷新
MaterialRequested    → MaterialRequestCard
ErrorOccurred        → ActivityStream + 错误提示
GenerationStarted    → ActivityStream
```

UI 严格经 /api/state 投影消费（无 UI 自行计算状态）。

---

## 3. Runtime Storage Boundary Verification

### 3.1 实测（workspace/permission_modes）

```
根目录: material.json knowledge.json outline.json script.json scene.json preview.json
        （当前指针，Artifact Reader ✅）
session/: material_requests.json + snapshot.json（Runtime Entity，❌ 不读）
versions/: <name>_v<N>.json（不可变历史）
assets/: 上传素材
```

### 3.2 Artifact Reader 判定表

| 文件 | all_artifacts() 读取 |
|------|---------------------|
| script.json / outline.json / scene.json 等（根指针） | ✅ |
| project.json | ❌（排除名单，C-020 修复后） |
| stale_index.json | ❌（排除名单，派生缓存可重建） |
| session/*.json | ❌（子目录天然不扫） |
| versions/*.json | ✅（仅命名解析用，非资产扫描） |

无平铺污染（P1/P2 两次修复后稳定）；Runtime Entity 归 session/（C-020）。

---

## 4. Generation Boundary Verification

### 4.1 无绕过判定矩阵

| Producer | LLM 输出 | Required Gate | Direct Write |
|----------|----------|---------------|--------------|
| Revision Generator（rewrite） | Candidate | Proposal（accept 才落盘） | ❌ |
| Outline Generator（propose） | CreationProposal | Proposal（accept 才写 outline） | ❌ |
| Material Parser（collect） | facts | 无（Agent 生产，用户后审阅） | ✅ |
| Script Writer（write_script） | narration | 无（Agent 生产，Step Review 审阅） | ✅ |
| Scene Planner（plan_scene） | scene 内容 | 无（Agent 生产，Scene Preview 观察） | ✅ |
| Renderer（render_preview） | HTML 派生 | 无（派生） | ✅ |

**判定：创作决策链路（accept/reject/approve/resolve）全部经门禁；LLM 直写仅存在于 Agent 生产动作（Workflow 4.1：Agent 可执行生产动作，不可替用户提交创作决策）。无 "LLM output → Artifact" 的决策绕过。**

### 4.2 审计扫描方法

全库 grep LLM 调用点（llm.chat）→ store.write 路径，逐条判定 Producer/Gate（本表）。

---

## 5. Known Deferred Items（out-of-scope 清单）

| 项 | 状态 | 备注 |
|----|------|------|
| Media Timeline（Timeline IR/Track/坐标/剪辑） | **intentionally excluded** | 见 Architecture Positioning（C-023）——渲染层投影，非 M1 缺失能力 |
| QualitySnapshot | Deferred → M2 | Spec Ready，Implementation Deferred（M1-Freeze-Audit G-04） |
| 完整 Session 恢复（任务/光标） | Deferred → M2 | M1 仅 pending_proposals 恢复（G-03/G-06） |
| Proposal archive / 历史 | Deferred → M2+ | C-021：M1 不建独立 Store |
| Candidate Pool / 多候选比较 / Ranking | Deferred → M2+ | 触碰 Preference Model |
| 素材搜索 Agent / Material Planner | Deferred → M2+ | C-018 三不做 |
| Agent 编排（SDK Agent 替代工具直通） | Deferred → M3 | 当前 MCP 工具直通模拟 |

---

## 6. Go/No-Go 判定

### MUST PASS（失败即 No-Go）

| 项 | 结果 |
|----|------|
| Revision Flow 闭环 | ✅ |
| Proposal Flow（creation/revision 共享 + Session 承载） | ✅ |
| MaterialRequest Flow（三动作持久化） | ✅ |
| Version correctness（+1 语义 / approve 不 bump / stale 传播） | ✅ |
| Storage boundary（无平铺污染） | ✅ |
| UI projection consistency（三视图全投影驱动） | ✅ |
| No bypass（Generation Boundary Matrix） | ✅ |
| Golden Path（模板 + Live） | ✅（模板已过；Live 运行中） |

### SHOULD PASS（不阻塞，文档化风险）

| 项 | 状态 |
|----|------|
| 完整 Session 恢复 | 部分（pending_proposals 已恢复）→ M2 |
| QualitySnapshot | 未实现 → M2 |
| Export 打磨 | 两段式 demo 已通 → M2 |
| 性能基准 | 未测（单项目规模，M2 测） |

### KNOWN LIMITATIONS（明确）

- M1 无 Media Timeline（设计决策，非欠债）
- M1 无 Quality scoring / fact_verification（仅 constraint_check）
- M1 无 Agent planning（工具直通模拟）
- M1 无 Proposal archive（M2+）
- GUI 部分展示仍为本地演示（预览画布静态示意等）

### 判定建议

**GO**（用户裁决，2026-08-03）——所有 MUST PASS 达成；SHOULD PASS 项均为明确边界延期（后续能力/工程增强/生命周期扩展/架构阶段选择），非被迫接受缺陷。

---

## 6b. M1 Freeze 声明

```
M1 Creator Workspace
Version: v2.3
Status: FROZEN
Decision: GO
Freeze Level: Hard Freeze

Post-Freeze Changes:
Only blocker fixes via F-xxx process
```

**锚点句**（后续所有设计的引用基准）：

> Creator Workspace is a Storyboard-driven creation environment. Storyboard units are the primary creator decision objects. Media Timeline is a downstream rendering composition generated from Storyboard, not a creation primitive.

---

## 7. Architecture Positioning（C-023）

### Creator Primitive

```
Storyboard Unit = 现有 ScriptStep（语义内容）+ Scene IR（视觉意图）
                + 创作元数据（Proposal 状态 / 素材依赖）的投影视图
```

- 不是新 Artifact，不引入独立存储权威（单一事实源：Script/Scene 仍是权威资产）
- 用户审核的是 Storyboard 单元（这一格讲什么/展示什么/是否符合意图），不是时间线

### Runtime Projection

```
Storyboard → compile → Media Timeline（渲染时投影，动态结果）
```

- Timeline 是语义投影 + 运行时解析（TTS 实际时长可改变时间排布）
- 音频时长反馈不影响 Creator Workspace 状态（音频 ≠ Timeline）

### Explicit Exclusion

M1 does not contain:
- Timeline Editor
- Track Model
- Start/End Coordinates
- Clip Arrangement

> Media Timeline is intentionally excluded because M1 operates on Storyboard units rather than temporal composition. Temporal representation is a downstream rendering projection, not a creation-state primitive.

### Timeline Responsibility Definition（未来职责冻结，C-023 延伸）

Timeline 只负责：
1. **Temporal Composition**——轨道时间组织（Audio/Visual/Subtitle 排列）
2. **Media Synchronization**——TTS 实际时长反馈 → 时长调整/字幕 timing/音画同步
3. **Editing Operations**——trim / split / merge / move / fade / transition

Timeline 不负责（属 Storyboard）：
```
❌ narrative decision
❌ content revision
❌ scene intention
❌ proposal approval
❌ material decision
```

---

## 8. Freeze Exception 流程（F-xxx）

Hard Freeze 后仅允许 blocker 修复；任何范围变更走例外流程：

```
F-xxx
Reason:  （blocker 修复 / 用户裁决）
Impact:  （是否触及 Runtime contract）
Approved:（用户批准记录）
```

编号体系区分：**C** = 规格变化（ChangeLog 审计）｜**A** = 已登记修订｜**F** = 冻结后允许修改。

---

## 9. M2 路线建议（RC 后）

```
M1 Hard Freeze（已冻结 2026-08-03）
    ↓
M2 Runtime Foundation
    ├── Runtime Persistence Review（Entity 恢复范围 inventory）
    ├── Session Recovery（完整）
    ├── Quality Layer（QualitySnapshot——是否进 Runtime Entity 待定）
    ├── Audio Runtime（TTS + 字幕，segment timing，无 Timeline IR）
    └── Export Pipeline
    ↓
M3 Creation Intelligence（Scene/Voice/Visual Proposal 挂在 Storyboard Unit 下，C-024）
    ↓
M4 Storyboard Compiler → Media Timeline → Render
```

M2 开工前先做 **M2 Architecture Review**，回答三个问题：
1. Session Recovery 到底恢复什么（Runtime Persistence Review 具体化）
2. Audio Runtime 的边界在哪里（segment timing 不引 Timeline IR）
3. Quality Layer 是否需要进入 Runtime Entity（QualitySnapshot 定位）
