# CodeNarrator — Wireframe v0.1

> 日期：2026-08-06 | 状态：**ACCEPTED**（用户审查通过，5 项修订已落实）
> 上位模型：Workflow Model v0.1 / Information Architecture v0.1 / Interaction Specification v0.1（全部 ACCEPTED）
> 层级：Workflow Model → Information Architecture → Interaction Specification → **Wireframe** → GUI Refactor
> 本文件：线框（布局骨架），重点验证 **信息密度 / 决策路径 / 状态可见性 / 跨 Area 转换**；不追求视觉效果。

## 0. 设计约束（冻结输入，Wireframe 只允许基于这些）

**Global 固定**：Top Bar / Assistant / Activity Stream / System Drawer
**Area 固定五个**：Workbench / Narrative Intent / Scene Decision / Mutation Handling / Production Runtime Control
**Interaction 固定**：Contextual Transition / Pending Routing / Proposal Approval / Version Evolution / Runtime Observation

**Wireframe 阶段禁止新增**：
- 全局快捷操作面板
- 跨 Area 操作按钮
- "一键完成全部流程"
- 直接编辑 Artifact
- AI 自动替用户提交修改
- 把 Assistant 做成主操作区

---

## 1. Global Shell

```
┌──────────────────────────────────────────────────────────────────────┐
│ Logo CodeNarrator │ 项目: 纪录片故事 v1 ▾ │ 导入 │ ⚙ │ L │  ← Top Bar
├──────────────────────────────────────────────────────────────────────┤
│ 状态: [Repo ✓] [Story ✓] [Scene 12/15] [Prod ▶运行中] [Final —]    │ ← Workspace Status Bar
├───────────┬─────────────────────────────────────┬────────────────────┤
│           │                                     │  Assistant（常驻）  │
│ 主导航     │         Area 内容区                 │  Why? 查看原因     │
│           │                                     │  What changes?    │
│ ▸ 项目工作台│                                     │  Proceed? 进入审批 │
│   故事蓝图 │                                     │  ────────────────  │
│   场景管理 │                                     │  ⋮ 系统内部        │
│   修改管理 │                                     │  聊天（意图入口）   │
│   制作交付 │                                     │                    │
├───────────┴─────────────────────────────────────┴────────────────────┤
│ ▸ 活动流（底部折叠条）  生产完成 · 修改已应用 · 导入完成（一级事件展开提示） │
└──────────────────────────────────────────────────────────────────────┘
```

**说明与标注**：
- **Top Bar**：Logo（→工作台）/ 项目切换（WF8）/ 导入（WF1）/ 设置（⚙：Application/Project/About）；**无系统内部入口**（移入 Assistant）
- **Workspace Status Bar**（冻结命名，不叫 Production Status Bar）：Top Bar 下常驻——是 **Workspace State Indicator** 而非 Job Notification（stale/outdated 是正常状态，需任何时间可见）。点击行为：
  ```
  if active runtime → Production Runtime Control（长任务观察）
  else → Workbench，focus 对应状态卡（Scene 12/15 → Workbench Pending Scene Attention）
  ```
  状态条是状态入口，不是 Area Shortcut
- **主导航**：5 个 Area，图标 + 中文名 + 英文小字；带 **Area Availability** 状态（Available / Locked / Active / Attention，见 §1.1）
- **Assistant**：右侧常驻（C-076），三动作 + 聊天；**系统内部入口在 Assistant 内**（header ⋮ → System Context：Agent Context / Evidence / Dependency——AI decision transparency，非 workspace 导航）；窄屏收起为浮动按钮
- **活动流**：底部折叠条，一级事件展开提示（Event Log 非 Notification Center）

### 1.1 Area Availability（导航能力状态，冻结）

| 状态 | 意义 | 呈现 |
|------|------|------|
| Active | 当前区域 | 高亮 |
| Attention | 存在 Pending | 角标 + 计数 |
| Available | 可以进入 | 正常 |
| Locked | 前置条件未满足 | 置灰 + 锁图标（点击提示前置条件） |

前置条件映射（数据来自现有投影）：

| Area | Locked 条件 | Attention 条件 |
|------|------------|----------------|
| 项目工作台 | 始终 Available | 任一 Pending 非空 |
| 故事蓝图 | 无工作区 | Intent Check 冲突 |
| 场景管理 | story 未就绪（checkpoint 未 done） | pending_scene_proposals 非空 |
| 修改管理 | 无 timeline/script 资产 | pending_modifications / pending_corrections 非空 |
| 制作交付 | 场景未确认（生产链未就绪） | 运行中 / partial / final stale |

优先级：Attention > Active > Available > Locked。这是 **Workflow Capability State**，不是 Navigation Mesh。

---

## 2. Workbench（项目工作台）

```
┌ 项目工作台 ─────────────────────────────────────────────────────┐
│ 生产进度（详细版）                                              │
│ ┌──────┐ ┌──────┐ ┌────────┐ ┌────────┐ ┌──────┐ ┌──────┐   │
│ │Repo  │ │Story │ │Scenes  │ │Production│ │Render│ │Final │   │
│ │ ✓    │ │ ✓    │ │ 12/15  │ │ ▶ 运行中 │ │ 待做 │ │ 待做 │   │
│ └──────┘ └──────┘ └────────┘ └────────┘ └──────┘ └──────┘   │
│                                                               │
│ 待办（Pending Actions）                                       │
│ ┌───────────────────────────────────────────────────────────┐ │
│ │ ● 3 个场景等待确认                           [进入场景管理] │ │
│ │ ● 1 个修改提案待批准                        [进入修改管理] │ │
│ │ ● 2 个时间修正待确认                        [进入修改管理] │ │
│ └───────────────────────────────────────────────────────────┘ │
│                                                               │
│ 下一步推荐（Next-Step）                                       │
│ ┌───────────────────────────────────────────────────────────┐ │
│ │ 下一步：确认场景（3 个待处理）                  [开始 →]    │ │
│ └───────────────────────────────────────────────────────────┘ │
│                                                               │
│ 项目摘要（Project Identity，非创作内容）                       │
│ 来源: github.com/xxx · 类型: 技术教程                          │
│ 创建: 2026-08-06 · 当前版本: Timeline v3                      │
└───────────────────────────────────────────────────────────────┘
```

**验证点**：
- 信息密度：待办区 3 行 = 全部决策点；无任何处理控件（Forbidden: 直接处理 Pending）
- 决策路径：Pending 点击 = **Attention Routing**（→ 目标 Area + filter=pending + focus=first unresolved，Interaction §5.1）
- 状态可见性：生产进度 6 步（含运行中高亮）；下一步推荐 = 唯一 Next-Step Navigation 聚合出口
- 跨 Area：仅此页可自由跳转（Contextual Transition 允许矩阵）
- **不回答"怎么讲"**：创作方向只属于故事蓝图（删除重复）——Workbench 只回答 Where am I / What needs attention

---

## 3. Narrative Intent（故事蓝图）

```
┌ 故事蓝图 ─────────────────────────────────────────────────────┐
│ 创作方向：技术教程 ▾                    [调整方向]              │
│ 语气·清晰平实 / 节奏·中速 / 密度·中（一行摘要）                 │
│                                                               │
│ 章节列表（默认折叠，点击展开）                                 │
│ ▸ 第 1 章 为什么需要边界                                      │
│ ▸ 第 2 章 工具集的实现                                        │
│ ▾ 第 3 章 权限与安全控制                                     │
│   ├ 钩子: "Agent 边界是权限模型的第一道防线"                  │
│   ├ payoff: ...                                              │
│   ├ 口播: "...（节点内展开全文）"                            │
│   └ 画面: 权限矩阵示意图                                      │
│                                                               │
│ Intent Check（规则冲突，无冲突时折叠为一行"无冲突"）           │
│ ⚠ 钩子策略与受众水平不匹配                     [重新生成]      │
└───────────────────────────────────────────────────────────────┘
```

**验证点**：
- 信息密度：章节默认折叠；创作方向一行摘要（[调整方向] → 现有 Intent Diff Dialog 流程）
- 决策路径：Apply 预设 = 唯一决策点（Intent Diff 确认）
- 状态可见性：Intent Check 冲突醒目（无冲突不占空间）
- 跨 Area：无出口（故事就绪状态由工作台/全局条展示）

---

## 4. Scene Decision（场景管理）

```
┌ 场景管理 ─────────────────────────────────────────────────────┐
│ [章节筛选 ▾] [状态筛选 ▾] [搜索场景...]                        │
│                                                               │
│ 第 3 章 架构设计（5 场景）                                    │
│ ┌──────┬──────────────────┬──────┬────────┬────────────┐    │
│ │ ID   │ 标题              │ 类型  │ 状态    │ 操作        │    │
│ ├──────┼──────────────────┼──────┼────────┼────────────┤    │
│ │03-01 │ 为什么需要边界      │ 陈述  │ 待确认  │ [Review]   │    │
│ │03-02 │ 工具集的实现        │ 流程  │ 已确认  │ [查看]      │    │
│ │03-03 │ 权限与安全控制      │ 对比  │ 已确认  │ [查看]      │    │
│ │...   │                    │      │        │            │    │
│ └──────┴──────────────────┴──────┴────────┴────────────┘    │
│                                                               │
│ ┌ 详情面板（右侧，选中行时）──────────────────────────────┐  │
│ │ 03-01 为什么需要边界                场景 · 陈述         │  │
│ │ [视觉] [配音] [状态]                                  │  │
│ │ 画面意图: ...  选择依据: 声明意图                     │  │
│ │ 配音: 预计 20s / 实际 19.5s        ▶ 试听             │  │
│ │ 状态: Pending Review               [Accept]           │  │
│ └─────────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────────┘
```

**验证点**：
- 信息密度：表格行高 ~48px（41 步 ≈ 2 屏，筛选/搜索可控）；**不铺平 41 张卡片、不铺平 41 个 audio**（试听在详情面板）
- 决策路径：Review → Accept 唯一动作（Forbidden: Edit Timeline / Start Render / Modify Script）
- 状态可见性：表格列状态（Draft/Pending Review/Accepted/Outdated/Regenerating）；详情面板标签页
- 跨 Area：无出口（pending 清空后由工作台推荐"开始制作"）

---

## 5. Mutation Handling（修改管理）

**Review 形态冻结：Master List + Detail Panel（页面内展开，不用 Dialog）**——Mutation 是一级 Workflow Area，Proposal Review 回 Dialog 会退化回 C-083 旧问题（列表→弹窗→批准）。Mutation 的核心是"Human understands impact → Approve"，diff 必须是工作流主体。Dialog 只允许删除/危险操作确认。

```
┌ 修改管理 ─────────────────────────────────────────────────────┐
│ [新建修改请求]（意图 → Proposal）                             │
│                                                               │
│ Proposed Changes（Master List）                               │
│ ┌──────────────────────────────┬───────────────────────────┐  │
│ │ 提案 #3  "第三章讲浅一点"      │  Proposal Detail          │  │
│ │         来源: Assistant      │  ───────────────          │  │
│ │         状态: Pending        │  Before                   │  │
│ │                              │   narration: 旧文本        │  │
│ │ 修正 #1  字幕偏移 +0.5s      │  After                    │  │
│ │         来源: Quality        │   narration: 新文本        │  │
│ │         状态: Pending        │  ───────────────          │  │
│ │                              │  Impact                   │  │
│ │                              │   Timeline v2 → v3        │  │
│ │                              │   配音需重生成             │  │
│ │                              │  [Accept] [Reject]        │  │
│ └──────────────────────────────┴───────────────────────────┘  │
│                                                               │
│ Applied Corrections（已应用，只读）                            │
│ 修正 #0  场景时长调整   已应用 · timeline v2                   │
└───────────────────────────────────────────────────────────────┘
```

**验证点**：
- 信息密度：双子域明确（Proposed Changes / Applied Corrections，统一 Flow 不统一生命周期）；Master-Detail 控制行密度
- 决策路径：点击提案 → Detail Panel（Before/After/Impact）→ Accept/Reject；Forbidden: Direct Edit Artifact
- 状态可见性：每条提案来源（Assistant/User Intent/Quality）+ 状态（Pending/Accepted/Rejected）+ 影响范围（版本变化）
- 跨 Area：Entry 多点（工作台/Assistant 预载/Quality 创建修正任务/Request Revision）；批准后停留（无自动跳转）

---

## 6. Production Runtime Control（制作交付）

```
┌ 制作交付 ─────────────────────────────────────────────────────┐
│ Production Pipeline                                          │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ Audio ✓ v3 │ Timeline ✓ v3 │ Render ▶ 运行中 │ Final 待做 │ │
│ │                                                        │ │
│ │                [开始制作] / [基于当前版本重新制作]        │ │
│ │                状态: Current · Timeline v3              │ │
│ └──────────────────────────────────────────────────────────┘ │
│                                                               │
│ ▸ 音频试听（折叠区，展开 = 章节试听列表，不铺平）               │
│ ▸ 字幕预览（只读）                                            │
│                                                               │
│ Quality                                                       │
│ ⚠ 2 警告 · 0 错误          [采集]  [创建修正任务 →]           │
│                                                               │
│ Final Output                                                  │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ final_v3.mp4 · 12:34 · timeline v3      [Preview]        │ │
│ │                                        [Open Folder]    │ │
│ └──────────────────────────────────────────────────────────┘ │
└───────────────────────────────────────────────────────────────┘
```

**验证点**：
- 信息密度：音频试听/字幕预览默认折叠（Production 42 章不铺平）；四阶段一行 chip
- 决策路径：Produce/Regenerate 文案区分（第一次 vs 版本重建）；[创建修正任务] = 唯一 Contextual Transition 出口（Quality 发现 → 修改管理）
- 状态可见性：四阶段状态 + partial 明细（n/m 章节 + 重试）+ Outdated 版本提示（"存在 v3 [基于当前版本重新制作]"）
- 跨 Area：入（工作台/全局状态条），出（Quality → 修改管理）

---

## 7. Desktop → 窄屏收缩规则（行为冻结，不冻结像素）

**Behavior breakpoint（不冻结 CSS 像素值——GUI 实现阶段按 Tailwind/container query/实际 viewport 决定）：**

| 行为档 | 行为 |
|--------|------|
| Desktop（三栏） | 完整：主导航 + Area + Assistant |
| Compact | Assistant 收起为浮动按钮（点击展开覆盖层，C-076 保留） |
| Tablet | 场景管理/修改管理 Detail Panel → 抽屉/覆盖层（Master List 保持） |
| Mobile | 主导航收为底部 Tab；Workspace Status Bar 简化（只显示运行中/失效项）；表格降为卡片行 |

**塌陷规则（冻结）**：
- 任何断点**禁止回到单列长滚动**——每个 Area 内部用折叠/表格/面板控制密度
- 场景管理 41 行表格在任何断点都不得退化为 41 张平铺卡
- 制作交付试听在任何断点都保持折叠区

---

## 8. 审查记录（2026-08-06 用户审查：ACCEPTED + 5 项修订）

| 审查项 | 裁决 | 修订位置 |
|--------|------|---------|
| 状态条常驻 | 保留，改名 **Workspace Status Bar**（Workspace State Indicator 非 Job Notification）；点击：active runtime → 制作交付，否则 → Workbench focus 对应状态卡（状态入口非 Area Shortcut） | ✅ §1 |
| 系统内部入口 | 移出 Top Bar，**放入 Assistant**（header ⋮ → System Context：Agent Context / Evidence / Dependency——AI decision transparency） | ✅ §1 |
| Mutation Review 形态 | **Master List + Detail Panel（页面内，不用 Dialog）**；diff 是工作流主体；Dialog 只允许删除/危险操作确认 | ✅ §5 |
| Workbench 重复 | 删除创作方向摘要 → **Project Identity**（来源/类型/创建/当前版本）；Workbench 不回答"怎么讲" | ✅ §2 |
| 窄屏断点 | **行为冻结不冻结像素**（Behavior breakpoint：Desktop/Compact/Tablet/Mobile） | ✅ §7 |
| Area Availability（补充） | 导航增加 Available / Locked / Active / Attention Required + 前置条件映射 + 优先级 | ✅ §1.1 + Interaction Spec §新 |

## 9. 与后续产物的接口

- **GUI Refactor**：本线框 + Interaction Spec + IA §5.2（pending_modifications 契约）为改造输入
- 数据源全部现有投影（/api/script/workspace 等），无新端点（pending_modifications 除外）
