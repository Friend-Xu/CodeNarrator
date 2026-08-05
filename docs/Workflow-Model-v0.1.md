# CodeNarrator — User Workflow Model v0.1

> 日期：2026-08-06 | 状态：**ACCEPTED**（用户裁决通过）
> 定位：产品模型层（Product Model Layer）——定义"用户如何完成一次内容生产，以及系统如何承载内容状态演化"。
> 层级：Workflow Model → Information Architecture → Interaction Specification → Wireframe/UI。本文件是 UI 重构的上位模型，不是页面设计。

## 0. 裁决 Basis

- Run #005 validated user journey
- C-086 boundary repair（Beta 边界修复）
- ADR-001 version semantics（Artifact Version 语义）
- C-087 implementation（版本实现）
- Post-Beta UX restructuring（Beta 后 UX 重构）

## 1. 核心模式

### 1.1 Content Creation Loop（内容创建环）——用户主路径

```
Import → Story → Scene Decision → Production → Delivery
```

定义：**用户主路径**（User Main Path），不是 Runtime Execution Pipeline。
未来引入 Runtime Job 时两者不混淆：本模型描述用户任务流，Runtime 描述执行细节。

### 1.2 Mutation Loop（内容演化环）——回退/修改路径

```
Signal
 ↓
Mutation Request
 ↓
Proposal
 ↓
Human Decision
 ↓
Timeline Version++
 ↓
Regeneration
```

- 中文固定术语：**内容演化环**；英文：Mutation Loop（保持 ADR 风格）
- **Proposal 是环的核心**：修改落地前必须先有 Proposal（Beta 核心原则之一，C-083）

### 1.3 本质

CodeNarrator 的核心不是 `input → output`，而是 **Content State Evolution（内容状态演化）**：
Timeline Version 驱动的循环生产（与 ADR-001/C-087 一致）。

## 2. 三个运行特征

### 2.1 等待密集

| 类型 | 示例 | 承载 |
|------|------|------|
| 可预测阶段等待 | Import（extracting → structuring → planning） | Job State（C-086） |
| 黑盒 Runtime 等待 | Produce Video（audio → timeline → render → compose） | 状态自愈 + 顶部状态条；Beta 接受按钮态，长期统一为 Runtime Job |

### 2.2 决策密集

```
AI Proposal → Human Decision → Artifact Mutation
```

CodeNarrator 的价值不是 AI 自动生成，而是**人工决策点**。UI 围绕 Decision Point 组织。

### 2.3 回退环（stale 是常态）

状态语义：`Current / Outdated / Regenerating`（不是 invalid/error）。
UI 不弹"失败"，而是"当前基于 Timeline v2，存在 v3 [查看差异][重新生成]"（C-085）。

## 3. 一级概念

### 3.1 Pending Actions（待办聚合）

```
Pending Actions = pending_scene_proposals + pending_modifications + pending_corrections
```

- **Derived User Attention Model**，不是 Source of Truth（来源：Timeline / Projection / Runtime State；只投影不产生新状态——C-085/C-087 一致）
- 工作台聚合展示；**处理权归 Area**（工作台只显示"3 个场景等待确认 [进入场景管理]"，不直接操作）

### 3.2 Timeline Version 驱动

内容状态以 Timeline Version 为锚点；一切变异最终落到 Timeline Version++。

### 3.3 Mutation Flow（两个来源统一）

```
User Intent ──────────────┐
                          ↓
Quality Signal ───────→ Mutation Request → 修改管理 → Proposal → Human Accept → Timeline Version++ → Production Runtime
```

- Quality Correction 与 Modification **统一为一个流程的两个来源**——都是 Timeline Mutation Request，区别只在来源（质量信号 vs 用户意图）
- 未来：自动质量修复 / 用户修改 / Agent 建议优化 都能进入同一模型

## 4. Area = Workflow Responsibility

| Area | 中文职责 | 英文 Workflow Responsibility |
|------|---------|------------------------------|
| 项目工作台 | 现在需要做什么？ | Pending Action Aggregation + Next-Step Navigation |
| 故事蓝图 | 为什么这样讲？ | Narrative Intent |
| 场景管理 | 具体怎么呈现？ | Scene Decision |
| 修改管理 | 哪里需要改变？ | Mutation Handling |
| 制作交付 | 当前生产状态是什么，如何控制输出？ | Production Runtime Control |

- "故事蓝图"的英文是 Narrative Intent，不是 Story Content——未来可能有技术教程/产品演示/Repo 解读等形态，"故事"只是中文 UI 表达
- 制作交付是 **Runtime 控制场**（开始生产/重新生成/导出），不只是状态观察场

## 5. 现状断裂点修复目标（本模型要解决的问题）

| # | 断裂点 | 现状 | 修复目标 |
|---|--------|------|---------|
| 1 | Request Revision 死路 | 点击只弹 toast（App.tsx:1134） | 创建 Mutation Request → 修改管理 |
| 2 | 修改入口锁死在聊天 | openModification 从聊天记录取 intent（App.tsx:780） | Assistant = 意图捕获入口；修改管理 = 处理场 |
| 3 | Quality → Correction 碎片化 | 采集/信号详情/修正处理分居三处 | Quality 发现 → Mutation Flow → 修改管理 |
| 4 | Scene 与 Story 混排 | 场景提案列表挂在 Story 栏 | 拆开：Narrative Intent 与 Scene Decision 是两个任务 |

## 6. 跨 Area 规则

### 6.1 允许：Contextual Transition（任务连续性跳转）

- 质量告警 → 查看修正 → 修改管理
- Assistant modification_request → 修改管理（预载 Proposal）
- 工作台 Pending Action → 对应 Area

### 6.2 禁止：Navigation Mesh（自由导航跳转）

- 禁止 Story → Production / Production → Scene / Scene → Modification 等互相快捷入口
- 每个 Area 不应该互相成为快捷入口（否则回到"所有东西都在一个页面"）

### 6.3 Accept 后不自动跳转

```
Accept Modification → Timeline vN+1 created → Production Job started → Global status update
```

用户保持当前上下文；重生成进度由全局状态条 + 制作交付 Pipeline 状态自愈承载（5s 轮询已存在）。

## 7. UI 原则

```
Area = Workflow Responsibility
Workbench = Pending Action Aggregation
Assistant = Intent Entry
Activity = System Fact Log
```

- 工作台 = 唯一状态汇总入口 + 唯一下一步推荐入口，非所有操作入口
- Assistant = 主动交互入口（修改请求/操作引导/下一步建议）
- Activity Stream = 事实记录（Import completed / Scene accepted / Modification applied / Render finished；不含 Agent 思考/推理链/对话内容——C-085/C-076 边界）
