# ADR-002: GUI Area Architecture

**状态**: ACCEPTED（2026-08-06，用户裁决 —— GUI Refactor 架构收敛）
**范围**: Creator Workspace GUI（GUI/src）——5 Area + Global Shell + Assistant 边界
**关联**: A-041（Spec-ChangeLog）、Workflow-Model-v0.1、Information-Architecture-v0.1、
Interaction-Specification-v0.1、Wireframe-v0.1、GUI-Refactor-Plan-v0.1

---

## ADR 2.1: Area Ownership

### 决策

每个 Workspace Area 拥有且只拥有一个业务域。业务动作唯一归属 Area 内部：

| Area | Owns | 禁止 |
|------|------|------|
| Workbench | pending routing、project identity（只读投影） | accept scene / 创建修改 / 处理待办 |
| NarrativeIntent | 创作方向（preset）、Story Blueprint、Intent Consistency | 修改 Timeline / 启动 Production |
| SceneDecision | 场景提案、场景确认（Accept） | Edit Timeline / Start Render / Modify Script |
| MutationHandling | 提案生命周期（Request → Proposal → Approve/Reject） | Direct Edit Artifact |
| ProductionRuntime | 生产链执行（Produce/Regenerate/Compose） | Modify Narrative / 编辑内容 |

### 冻结语句

```
Assistant -> mutation          禁止（只发 intent）
SystemContext -> execute       禁止（只解释）
Workbench -> accept            禁止（只路由）
Production -> edit timeline    禁止（只执行）
Narrative -> render            禁止（只定义意图）
```

### 理由

GUI Refactor 前 App.tsx 单文件混合所有业务入口，任何动作可以到达任何
Artifact（隐藏转换路径）。Area Ownership 使业务动作在 UI 层有了可审计的
唯一归属——"谁可以做什么"由组件结构直接表达，而非散落在按钮 handler。

---

## ADR 2.2: Projection First

### 决策

GUI 不产生业务事实，只消费后端投影。数据流单向：

```
Backend Domain
     ↓
Projection（/api/script/workspace 等只读端点）
     ↓
Adapter（Context Adapter 等纯函数）
     ↓
ViewModel（SystemContextViewModel 等）
     ↓
UI（Area / Global 组件）
```

### 冻结语句

```
UI fetch domain object           禁止（只允许投影端点）
UI reconstruct state             禁止（不重算 duration/version/stale）
Dialog own temporary workflow    禁止（Dialog 只用于删除/危险操作确认）
```

### 既有实例

- pending_modifications：Projection ≠ Domain Object——只给 attention item
  （id/summary/source），full proposal 由 Mutation Area 按需加载
- SystemContextViewModel：Drawer 只吃 ViewModel，不直接消费
  ExplanationView/ImpactReportView 等 domain view（防 Drawer 演变成万能 Inspector）
- ProductionStage：C-085 状态字段由后端派生，GUI 只渲染

### 理由

UI 一旦自行重建状态，就会产生第二套事实来源（GUI 计算 vs 后端投影），
后续任何变更都要双路径回归。Projection First 保证 GUI 是纯渲染层。

---

## ADR 2.3: Assistant Boundary

### 决策

Assistant 是"意图入口 + 解释入口"，不是执行器。Assistant 唯一产出是
AssistantIntent（A-041 契约）：

```ts
type AssistantIntent =
  | { type: 'mutation_request'; payload: { text: string } }
  | { type: 'explain_context'; payload: { subjectId: string } }
  | { type: 'navigate_review'; payload: { area: 'mutation' | 'production'; focus?: string } }
```

去向矩阵：

| Intent | 去向 | 权限 |
|--------|------|------|
| mutation_request | MutationHandling（navigateArea） | 创建请求，不修改 |
| explain_context | SystemContextDrawer | 查看解释 |
| navigate_review | 对应 Area | 导航 |

### 冻结语句

```
assistant.execute(action)     禁止（不存在此方法）
assistant.approve()           禁止
assistant.modify()            禁止
assistant.render()            禁止
```

Chat 的 action 响应（action_request / modification_request）只渲染导航按钮，
路由到对应 Area 由人工完成决策。SystemContextDrawer 无 Approve/Reject/Apply/Execute。

### 理由

CodeNarrator 从 Agent 产品设计上最重要的边界：AI 可观察、可建议、可解释，
但永远不拥有生产权限（延续 M3~M10 治理链：AI 建议 → 人类决策 → 既有
Runtime）。GUI 层把这条治理链落实到交互形态——Assistant 面板中不存在
任何业务 command 的按钮到 handler 直连。

---

## 审查记录（2026-08-06）

- 用户裁决：GUI Refactor 架构收敛，ARCHITECTURE ACCEPTED
- 三 ADR 全部按用户冻结框架落档（Area Ownership / Projection First / Assistant Boundary）
- 实施验证：Step 8D 全量 grep 禁词 0（openModification/approveModification/runPlan
  仅注释；produceVideo/applyPreset/composeFinal/genChain 仅 Area 层合法归属）
- 后续增强（产品阶段，非本 ADR 范围）：Area Availability + Attention Routing +
  Recovery Guidance（状态驱动的工作流引导）
