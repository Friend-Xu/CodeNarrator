# CodeNarrator — GUI Refactor Implementation Plan v0.1

> 日期：2026-08-06 | 状态：**ACCEPTED**（用户审查 CONDITIONAL ACCEPTED，6 项修订已落实）
> 上位约束（全部 ACCEPTED）：Workflow Model v0.1 / Information Architecture v0.1 / Interaction Specification v0.1 / Wireframe v0.1
> 本文件：架构契约 → 代码实现的桥接层——回答组件如何拆、旧逻辑如何迁移、哪些 state/API 保留、改造顺序如何避免 App.tsx 爆炸。

## 1. Refactor Goal

**不是重写 UI，是重组责任。**

```
Current:                              Target:
ScriptWorkspaceView                    WorkspaceShell
    ↓                                     ↓
App.tsx (2215 行单文件)              ├── Global Components（5 个 Area 共享）
    ↓                                 ├── Area Router（Area Availability 驱动）
mixed responsibility UI               ├── Areas（5 个，各自 Owns/Forbidden）
                                      └── Shared Projection Hooks（单一数据源）
```

现状基线（代码事实）：
- App.tsx 2215 行单文件：App() 外壳 + ScriptWorkspaceView（~1200 行）+ Legacy 视图（overview/review/scene 不可导航）+ 13 个 Dialog + 40+ useState
- 数据源单一：`/api/script/workspace` 5s 轮询投影（ScriptProj）+ 少量独立端点
- 全局机制：busy（互斥按钮态）/ notice / emit（活动流）

## 2. Component Architecture（冻结）

```
GUI/src/
├── app/
│   ├── WorkspaceApp.tsx          ← 新根（替代 App.tsx 的 script 视图壳）
│   ├── WorkspaceRouter.tsx       ← Area 切换（transition contract 驱动）+ Availability 门控
│   └── WorkspaceContext.tsx      ← 共享投影状态（边界冻结，见下）
│
├── components/
│   ├── global/
│   │   ├── TopBar.tsx            ← Logo / 项目切换 / 导入 / 设置
│   │   ├── WorkspaceStatusBar.tsx← 5 项状态（Workspace State Indicator）
│   │   ├── AssistantPanel.tsx    ← 三动作 + 聊天 + ⋮ 查看依据（Transparency 入口）
│   │   ├── ActivityStream.tsx    ← 底部折叠条 + 事件分级（一级/二级）
│   │   └── TransparencyDrawer.tsx← Transparency Layer（见 §3.1 修订：不叫 System Context）
│   │
│   ├── navigation/
│   │   ├── AreaNavigation.tsx    ← 5 Area 导航 + Active/Attention/Available/Locked
│   │   └── AreaAvailabilityBadge.tsx
│   │
│   └── common/
│       ├── StatusChip.tsx / SectionHeading.tsx / PreviewCanvas.tsx（现有，抽出）
│       └── DetailPanel.tsx       ← Master-Detail 布局共用壳（Scene/Mutation 复用）
│
├── areas/
│   ├── Workbench/
│   │   ├── WorkbenchView.tsx     ← 生产进度详细版 + 下一步推荐
│   │   ├── PendingActions.tsx    ← 三件套聚合（Attention Routing）
│   │   └── ProjectIdentity.tsx   ← 来源/类型/创建/当前版本
│   │
│   ├── NarrativeIntent/
│   │   ├── NarrativeIntentView.tsx
│   │   ├── ChapterTree.tsx       ← 章节折叠树（hook/payoff/口播/画面）
│   │   ├── IntentCheck.tsx       ← 规则冲突 + 重新生成
│   │   └── DirectionSummary.tsx  ← 创作方向一行 + [调整方向]（Intent Diff Dialog）
│   │
│   ├── SceneDecision/
│   │   ├── SceneDecisionView.tsx ← Master List + Detail Panel 布局
│   │   ├── SceneTable.tsx        ← 章节分组表格 + 筛选/搜索
│   │   └── SceneDetailPanel.tsx  ← 视觉/配音/状态标签页 + 试听 + Accept
│   │
│   ├── MutationHandling/
│   │   ├── MutationView.tsx      ← 双子域 + Master-Detail 布局
│   │   ├── ProposalList.tsx      ← Proposed Changes（pending_modifications attention items）
│   │   ├── ProposalDetail.tsx    ← full proposal（按需加载）+ Before/After/Impact + Accept/Reject
│   │   └── CorrectionHistory.tsx ← Applied Corrections（只读）
│   │
│   └── ProductionRuntime/
│       ├── ProductionView.tsx
│       ├── PipelineStatus.tsx    ← 四阶段 + Produce/Regenerate 语义
│       ├── AudioReview.tsx       ← 折叠试听区
│       ├── SubtitlePreview.tsx   ← 现有组件迁入
│       ├── QualitySummary.tsx    ← 采集 + 计数 + [创建修正任务→]
│       └── FinalOutput.tsx       ← Preview / Export / Open Folder
│
└── hooks/
    ├── useWorkspaceProjection.ts ← 5s 轮询 + 派生（deriveProgress/Area Availability）
    ├── usePendingActions.ts      ← 三件套聚合（Derived，非 Source of Truth）
    ├── useRuntimeStatus.ts       ← prodState 独立拉取（M7-01）
    └── useMutationFlow.ts        ← Request → Proposal → Accept 链
```

### 2.1 WorkspaceContext 边界（冻结：承载状态，不承载业务 command）

```
WorkspaceContext
{
  projection:  ScriptProjection        // /api/script/workspace 轮询投影
  runtime:     RuntimeStatus           // prodState（独立拉取）
  ui:          { busy, notice, activityEvents }
  actions:     { refreshWorkspace(), emitActivity() }   // 仅此两个
}
```

**禁止**：Context 承载业务 command（createMutation / acceptScene / produceVideo / applyPreset…）。

原因：Context 承载业务 command → Area → Context → API → 重新形成 App.tsx God Object（只是换名）。业务 command 属于各 Area 内部（Area owns workflow），Context 只做投影分发与 UI 通知。

## 3. App.tsx 拆解策略

**不一次删除 App.tsx。两阶段拆解，App.tsx 暂时作为 legacy container。**

### Phase 1：Shell Extraction

```
App.tsx → WorkspaceApp.tsx
```

迁移（全部现有代码）：
- TopBar（header，line 2213）+ 项目切换（projectAnchor Menu）
- WorkspaceStatusBar（ProgressStrip，line 568-588）
- AssistantPanel（line 1406-1455 四栏 Assistant）
- ActivityStream（line 236-238 + streamEvents 派生）
- AreaNavigation（NAV_ITEMS，line 21-24 → 5 Area）
- 创建/导入 Dialog（line 1571-1609）
- SystemContextDrawer（devOpen Drawer，line 1459-1567）+ 治理解释视图迁入

### Phase 2：Area Extraction（按依赖链，Scene 先于 Production）

**顺序依据**：Scene 是 Production 的输入边界——先迁 Scene，Production 消费真实 scene 状态，避免过渡 mock / 引用旧 state 的过渡污染。

| 批次 | Area | 迁移来源（代码位置） | 理由 |
|------|------|---------------------|------|
| 1 | Workbench | deriveProgress + pending 派生 + emit | 新架构中心，无后端依赖 |
| 2 | SceneDecision | Scenes 卡（1162-1203）+ sceneProps 列表 | Production 的输入边界；列表 + detail panel 形态独立 |
| 3 | ProductionRuntime | Media Production（1209-1287）+ 字幕（1290-1298）+ Quality（1355-1371）+ Final Output | 消费真实 scene 状态 |
| 4 | MutationHandling | C-083 modification（770-809/1854-1881）+ Corrections（1374-1402） | **依赖 Step 0 的 pending_modifications** |
| 5 | NarrativeIntent | Story Blueprint（1131-1146）+ Intent Check（1149-1159）+ 创作方向（1108-1125）+ 换预设 Dialog（1612-1634） | 与旧 UI 耦合最深，最后迁 |

### 3.1 WorkspaceRouter transition contract（冻结：禁止 setActiveArea 直设）

所有 Area 切换必须走统一契约：

```ts
navigateArea(
  area: AreaKey,
  { reason, focus, filter }
)
```

示例：

```
Workbench pending_modifications=3 点击
  → navigateArea("MutationHandling", { reason: "pending_action", filter: "pending", focus: "first" })

Assistant modification_request
  → navigateArea("MutationHandling", { reason: "assistant_intent", filter: "pending", focus: "proposal#3" })

WorkspaceStatusBar 长任务点击
  → navigateArea("ProductionRuntime", { reason: "runtime_observation", focus: "pipeline" })
```

禁止：`setActiveArea("mutation")` 直设——否则 Assistant / StatusBar / Workbench 各自实现跳转，Attention Routing 契约失效。

## 4. Data Contract Change（Step 0，先于一切）

**新增 `pending_modifications` 进 workspace projection**（后端，非 GUI）：

```json
// /api/script/workspace projection（目标字段冻结）
{
  "pending_modifications": [
    {
      "id": "",
      "type": "mutation_proposal",
      "source": "assistant | user | quality",
      "status": "pending",
      "target": { "artifact": "", "timeline_version": "" },
      "summary": ""
    }
  ]
}
```

- 语义：Pending Actions Derived Projection——只含 actionable pending，**不叫 modifications**（避免包含历史）
- **Projection ≠ Domain Object**：Workbench 只消费 attention item（id/summary/source/count），**不接触 Proposal 内部结构**；full proposal（old/new/impact 明细）由 Mutation Area 按需加载（loadProposal(id)）
- 现状：C-083 proposal 只在 Dialog 打开时获取（App.tsx:779-793），不在投影中
- 涉及：src/services/script.py 投影聚合处 + 契约测试（tests/test_services_script.py 或对应测试文件）
- 不做此项 → MutationHandling 无列表数据源 → C-083 再次孤立（IA 冻结的核心动机）

## 5. Mutation Flow API Boundary（冻结）

**删除旧路径：**

```
Assistant → openModification() → Dialog → proposal     ❌ 删除
```

**新路径：**

```
Assistant.onMutationIntent(intent)  → 创建 Mutation Request → 跳转 Mutation Area（预载）
```

组件边界接口：

```
Assistant:
  onMutationIntent(intent: string)          // 意图捕获入口（modification_request 响应）
  onActionRequest(planId)                   // 治理审批流（保留既有 runPlan/decidePlan）

MutationHandling:
  loadProposals()                           // usePendingActions（pending_modifications）
  loadProposal(id)                          // Detail Panel 展开
  approveProposal(id) / rejectProposal(id)  // → Timeline vN+1 → Production Job
  createMutationRequest(intent)             // 新建入口（页面内，非 Dialog）

ProductionRuntime:
  observeRuntimeJob()                       // useRuntimeStatus（5s 轮询 + 状态条联动）
```

## 6. Refactor Order（冻结）

```
Step 0  Projection contract（pending_modifications 后端 + 契约测试）——唯一后端变更
Step 1  Global Shell extraction（WorkspaceApp + TopBar/StatusBar/Assistant/Activity/Nav/Drawer）
Step 2  Workspace Router（navigateArea transition contract + Area Availability 门控 + Attention Routing 落位）
Step 3  Workbench migration（第 1 批 Area；验证：独立运行 + Pending 聚合）
Step 4  SceneDecision migration（第 2 批；Master-Detail 复用 DetailPanel）
Step 5  ProductionRuntime migration（第 3 批；消费真实 scene 状态）
Step 6  MutationHandling migration（第 4 批；依赖 Step 0）
Step 7  NarrativeIntent migration（第 5 批；含换预设流程）
Step 8A 移除 legacy 视图渲染分支（LEGACY_VIEWS: overview/review/scene 从 Router 移除）；
        代码保留（git history + temporary archive），周期 = 一个稳定版本
Step 8B 确认 Golden Path / Browser Test / pytest 全绿后，删除 archive
```

每步验收通过后才进下一步；任何一步可独立回退。

## 7. 既有 Dialog 去向（Wireframe 冻结：Dialog 只允许删除/危险操作确认）

| Dialog | 去向 |
|--------|------|
| 创建/导入（1571） | TopBar 导入入口（Dialog 保留——独立任务） |
| 换预设（1612） | NarrativeIntent DirectionSummary [调整方向]（Dialog 保留——Intent Diff 是决策视图） |
| 场景候选（sceneOpen） | SceneDetailPanel 内联（不 Dialog） |
| Change Proposal（modOpen） | MutationHandling ProposalDetail（不 Dialog） |
| Correction（corrOpen） | MutationHandling 新建入口（不 Dialog） |
| Impact / Plan / Explanation / Quality Context | **TransparencyDrawer** 内容区（Transparency Layer：Evidence / Dependency / Agent Context / Proposal Explanation / Quality Evidence；UI 名"查看依据"，不暴露 System Context 字样） |
| Final Preview（previewOpen） | ProductionRuntime FinalOutput 内联 |
| SRT 查看 | 保留只读 Dialog（轻量） |
| 删除确认（removeTarget） | Dialog 保留（危险操作，Wireframe 允许） |

### 7.1 Transparency Layer（冻结命名与边界）

**内部概念**：`SystemContextDrawer = Transparency Layer`——给技术用户看"AI 决策依据"。

```
Transparency Layer 包含：
- Evidence（质量信号证据 / 影响报告）
- Dependency（依赖链）
- Agent Context（M8-01）
- Proposal Explanation（Why/Impact/Plan）
- Quality Evidence（信号 raw）
```

**UI 呈现**：Assistant header `⋮ → 查看依据`。不向普通用户暴露"System Context"字样（避免被理解为系统设置）。

## 8. Acceptance Criteria（架构验收，非"页面完成"）

### Shell
- Assistant 不拥有业务操作（只发意图/解释，动作进 Area）
- Activity Stream 不出现对话内容（事件分级：一级展开/二级进历史）
- Workspace Status Bar 不成为导航（点击 → 制作交付或 Workbench focus，非 Area Shortcut）
- 窄屏任一档不回到单列长滚动（塌陷规则，Wireframe §7）

### Area（每个 Area）
- Owns 数据展示：Consumes 仅限 IA 契约字段
- 无越权操作：Forbidden Actions 在 UI 层不可达（无对应控件）
- Pending 处理权唯一：三件套只在所属 Area 可处理
- Area Availability：Locked Area 不可进入（显示前置条件），Attention 角标正确

### Mutation 闭环（核心）
```
Request → Proposal → Accept → Timeline Version++ → Runtime
```
- Request 不产生 Artifact（无直接修改控件）
- 批准后不自动跳转（全局状态条承载进度）
- pending_modifications 与 runtime 状态一致（投影契约测试）

### 回归
- 现有测试全绿（`python/python.exe -m pytest tests/ -q`）
- e2e 模板模式（verify）走通：导入 → 故事 → 场景确认 → 生产 → 出片
- 浏览器验证（golden path + 边缘）：每个 Area 的 Entry/Exit 与 Attention Routing

## 9. 风险与缓解

| 风险 | 缓解 |
|------|------|
| 迁移中旧逻辑污染新 Area | 分批迁移 + 每步验收；Area 组件只 Consumes 契约字段 |
| pending_modifications 后端变更拖期 | Step 0 独立先行，GUI 用现有 corrections 形态对齐 |
| 40+ useState 迁移遗漏 | 按 Area 清单核对（§2 组件树 ↔ §3 迁移来源表） |
| 轮询/通知机制重复 | WorkspaceContext 单例（proj/busy/notice/emit），Area 只读消费 |
| Dialog 清理遗漏 | §7 去向表逐项核对 |

## 10. 审查记录（2026-08-06 用户审查：CONDITIONAL ACCEPTED，6 项修订）

| 修订项 | 裁决 | 落实位置 |
|--------|------|---------|
| WorkspaceContext 禁止业务 command | Context 只承载 projection/runtime/ui/actions（refreshWorkspace/emitActivity）；禁 createMutation/acceptScene/produceVideo（防 God Object 换名） | ✅ §2.1 |
| Area 迁移顺序 | Scene 先于 Production（Scene 是 Production 输入边界，避免过渡 mock/旧 state 污染）：Workbench → Scene → Production → Mutation → Narrative | ✅ §3 Phase 2 |
| SystemContextDrawer 命名 | 内部 = **Transparency Layer**（Evidence/Dependency/Agent Context/Proposal Explanation/Quality Evidence）；UI 名"查看依据"，不暴露 System Context | ✅ §7.1 |
| 换预设 Dialog 保留 | 通过（Decision Review 本质）；Dialog 只能展示 Before/After/Impact/Confirm，不能改参数表 | ✅ §7 去向表 |
| Step 8 拆两阶段 | 8A 移除 Router 渲染分支（代码保留 archive，周期一个稳定版本）→ 8B 验证通过后删除 | ✅ §6 |
| pending_modifications 字段冻结 | {id, type: mutation_proposal, source, status, target{artifact, timeline_version}, summary}；**Projection ≠ Domain Object**——Workbench 只消费 attention item，full proposal 由 Mutation Area 按需加载 | ✅ §4 |
| Router transition contract（补充） | navigateArea(area, {reason, focus, filter})；禁止 setActiveArea 直设 | ✅ §3.1 |

修订完成后状态：**ACCEPTED → 进入 Step 0（pending_modifications projection）**。
