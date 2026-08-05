# CodeNarrator — Interaction Specification v0.1

> 日期：2026-08-06 | 状态：待审查（草稿）
> 上位模型：docs/Workflow-Model-v0.1.md（ACCEPTED）+ docs/Information-Architecture-v0.1.md（ACCEPTED）
> 层级：Workflow Model → Information Architecture → **Interaction Specification** → Wireframe/UI
> 本文件回答：每个 Area 用户如何操作（Entry → Intent → Actions → Decision Point → State Transition → Exit），以及三个核心闭环的状态机。

## 1. 交互模式总则

1. **内容变更必经 Proposal**：所有内容变更走"AI 产候选 → Human Decision → Artifact Mutation"（Beta 核心，C-083）
2. **慢操作必须有即时反馈**：LLM / TTS / 生产长操作需转圈 / 阶段 / 状态条；禁 mock 进度（阶段来自真实执行状态，C-086-B）；长任务可离开页面，由全局状态条承载
3. **状态语言**：`Current / Outdated / Regenerating`（不弹"失败"）；呈现为"当前基于 Timeline v2，存在 v3 [查看差异] [重新生成]"（C-085）
4. **Pending 展示与处理分离**：工作台聚合展示（计数 + 入口），处理权在所属 Area
5. **Accept 后不自动跳转**：批准动作完成后停留当前上下文，重生成进度由全局状态条承载

## 2. 三个核心闭环（决定 Wireframe 正确性）

### 2.1 Scene Accept Flow（场景决策环）

**Scene Status（冻结，不只 Pending/Done）：**

```
Draft → Pending Review → Accepted → Outdated → Regenerating
```

- 版本演化会出现 stale：timeline v2 存在但 scene decision 基于 v1 → Outdated → Regenerating
- 场景确认只是 **Scene Decision**，不是 Timeline Mutation、不是 Production Trigger（IA 冻结：Cannot edit timeline / control production）

```
Entry Condition:  pending_scene_proposals 非空
                   （工作台待办计数 + 场景管理提案列表同步出现）
        ↓
User Intent:      确认 / 暂缓某个场景提案
        ↓
Available Actions:Review（查看场景类型 / 目的 / 选择依据 origin+intent）
                  → Accept（确认）/ 暂缓（不做，保留 pending）
        ↓
Decision Point:   Accept = 人工决策（AI 只产候选；无"直接生成"）
        ↓
State Transition: scene decision result（scene 资产版本创建）
                  场景卡状态：Pending Review → Accepted
                  该场景 Proposal 从 pending 移除（响应即投影，reload 后 state identical）
        ↓
Exit Condition:   pending 清空 → 生产链就绪
                  工作台下一步推荐变为"开始制作"（不自动跳转）
```

### 2.2 Mutation Flow（内容演化环）

**对象模型（冻结，Mutation Request ≠ Mutation Proposal）：**

```
Mutation Request     Agent / User 提出变化意图（"第三章讲浅一点" = Request，不是 Proposal）
        ↓
Mutation Proposal    生成候选（old / new / impact：timeline v2 → v3）
        ↓
Human Decision
        ↓
Timeline Mutation    Timeline vN+1
```

- 用户批准的是 **Proposal**（含 change / impact），不是 Request（只有意图）
- Proposal before mutation（Beta 核心，C-083）

**修改管理双子域（冻结状态集，统一 Flow 不统一生命周期）：**

```
├── Proposed Changes
│     来源：Assistant / User Intent / Quality Signal
│     状态：Pending → Accepted / Rejected
│
└── Applied Corrections
      来源：Timeline Correction（事实修正）
      状态：Applied / Archived
```

- Correction 是事实修正（detected → confirmed → patch applied），Proposal 是内容变化——生命周期不同，展示分域

```
Entry Condition:  User Intent（Assistant 对话 / Story Blueprint Request Revision）
                  或 Quality Signal（制作交付 Quality 概要 → 创建修正任务）
        ↓
User Intent:      表达修改意图（"第三章讲浅一点" / "字幕偏移 0.5s"）
        ↓
Available Actions:创建 Mutation Request → Proposal 生成（候选 + 影响范围）
                  → 批准（Approve）/ 拒绝（Reject）
        ↓
Decision Point:   批准 = 人工决策（Proposal before mutation；无直接修改）
        ↓
State Transition: Timeline vN+1（修正）或版本重生成（修改）
                  → Production Job started → 全局状态更新
        ↓
Exit Condition:   批准后停留当前上下文（修改管理页）
                  重生成进度：全局状态条 + 制作交付 Pipeline 状态自愈（5s 轮询）
```

### 2.3 Production Runtime（生产运行环）

**状态机（冻结）：**

```
Idle → Produce → Preparing → Running (audio → timeline → render) → Completed → Delivery Ready
                                        │
                                        ├── Partial（audio 部分失败：明细 + 重试）
                                        └── Failed

版本维度：Current: Timeline v3 / Previous Render: v2 / State: Outdated
```

**Produce ≠ Regenerate（冻结语义）：**

```
Produce:    第一次生产（从当前 Timeline Version 起）
Regenerate: 基于新 Timeline Version 重建（上游变化后的恢复）
```

- UI 文案用"基于当前版本重新制作"，不用"重新生成视频"——让用户知道版本关系

```
Entry Condition:  场景全确认（生产链就绪）→ 制作交付可操作
        ↓
User Intent:      开始生产 / 重新制作 / 出片
        ↓
Available Actions:Produce Video（audio → timeline → render → compose 全链）
                  Regenerate（基于新 Timeline Version 重建）
                  Preview / Export / Open Folder（Final Output 就绪后）
                  Quality 采集（只观察，不修改）
                  [创建修正任务]（Contextual Transition → 修改管理）
        ↓
Decision Point:   无人工决策点（Run 是已授权动作；Export 无二次确认——与现状一致）
                  partial 如实显示（audio 部分失败 → 失败章节明细 + 重试）
        ↓
State Transition: Idle → Preparing → Running → Completed / Partial → Delivery Ready
                  Outdated（上游变化）
        ↓
Exit Condition:   Final Output 就绪（Preview / Open Folder）
                  Quality Issue → 修改管理（唯一 Contextual Transition 出口）
```

## 3. Area 交互规格（六段式）

### 3.1 项目工作台（Workbench）

| 段 | 内容 |
|----|------|
| Entry Condition | 默认落地页 / 顶部项目切换后 / 导入完成后 |
| User Intent | "现在需要做什么？" |
| Available Actions | Pending Action 计数（→ 对应 Area）；下一步推荐（→ 对应 Area）；创建 / 导入 / 恢复 |
| Decision Point | 无（不直接处理 Pending） |
| State Transition | 无（纯展示 + 导航意图） |
| Exit Condition | 进入其他 Area |

展示形态：生产进度 5 项状态（repository / story / scenes / production / final）+ 三类 Pending 计数 + 下一步推荐动作。Pending 项只显示"3 个场景等待确认 [进入场景管理]"。

Forbidden: 直接处理 Pending（不操作提案）；不承载任何内容创作

### 3.2 故事蓝图（Narrative Intent）

| 段 | 内容 |
|----|------|
| Entry Condition | 主导航进入；story 未就绪时从工作台进入 |
| User Intent | 查看/调整"为什么这样讲" |
| Available Actions | 章节折叠展开（hook / payoff / narration / visual）；创作方向摘要行 → [调整方向] 展开参数 → 选候选 → Intent Diff 预览 → Apply；Intent Check 冲突 → 重新生成 |
| Decision Point | Apply 预设（Intent Diff 确认后才重跑） |
| State Transition | Plan Axes 重跑 → Story Blueprint candidate update → 下游（场景/生产）stale |
| Exit Condition | 故事就绪（场景生成能力就绪，不自动跳转） |

Forbidden: 显示/编辑生产状态细节；直接修改章节内容（内容变更走修改管理）

### 3.3 场景管理（Scene Decision）

| 段 | 内容 |
|----|------|
| Entry Condition | 主导航进入 / 工作台"确认场景" |
| User Intent | 确认"这个视频由哪些场景组成" |
| Available Actions | 场景卡表格（章节分组 / 状态筛选）；提案 Review → Accept；详情面板标签页（视觉 / 配音 / 状态）+ 章节音频试听 |
| Decision Point | Accept（人工决策） |
| State Transition | scene decision result（资产版本创建，供 Production 消费；非 Timeline Version） |
| Exit Condition | pending 清空 → 工作台推荐"开始制作" |

Forbidden: Edit Timeline / Start Render / Modify Script（职责漂移的最大历史风险点）

### 3.4 修改管理（Mutation Handling）

| 段 | 内容 |
|----|------|
| Entry Condition | 主导航 / 工作台待办 / Assistant modification_request（预载 Proposal）/ 制作交付创建修正任务 / Story Blueprint Request Revision |
| User Intent | "哪里需要改变？" |
| Available Actions | 子域 **Proposed Changes**：提案列表 → Review（候选 + 影响范围）→ 批准 / 拒绝；子域 **Applied Corrections**：已应用历史（只读）；新建 Mutation Request（意图 → 提案） |
| Decision Point | 批准 / 拒绝（Proposal before mutation） |
| State Transition | 批准 → Timeline vN+1 → Production Job started（全局状态更新） |
| Exit Condition | 批准后停留当前上下文（进度由全局状态条承载） |

Forbidden: Direct Edit Artifact（无直接编辑；用户输入禁止直接写入 Artifact）；处理场景提案

### 3.5 制作交付（Production Runtime Control）

| 段 | 内容 |
|----|------|
| Entry Condition | 主导航 / 工作台"开始制作" / 全局状态条点击（长任务观察） |
| User Intent | 生产与出片："现在产出状态如何，如何控制输出" |
| Available Actions | Produce / Regenerate；音频试听（折叠区）；字幕预览（只读）；Quality 采集；Final Output（Preview / Export / Open Folder）；[创建修正任务]（Contextual Transition） |
| Decision Point | 无（Run 已授权；partial 如实显示） |
| State Transition | Idle → Preparing → Running → Completed / Partial → Delivery Ready；Outdated（上游变化） |
| Exit Condition | Final Output 就绪；Quality Issue → 修改管理 |

Forbidden: Modify Narrative / 编辑 timeline 内容（不经修改管理直接改）

## 4. 全局组件交互

| 组件 | 交互定义 |
|------|---------|
| 顶部条 | Logo（点击 → 工作台）；项目切换（下拉菜单，WF8）；导入（Dialog：URL / 文件 / 预设，WF1）；设置（⚙ 菜单：Application / Project / About） |
| Assistant | 三动作（Why? / What changes? / Proceed?）+ 聊天输入；modification_request 响应 → [打开修改提案] 跳修改管理并预载；action_request 响应 → 治理审批流；**contextual links 不算导航捷径** |
| Activity Stream | 底部折叠条；默认折叠；**事件分级**（见下）；高度/动画由 Wireframe 定 |
| 系统内部 | Drawer（Agent Context / 质量信号 raw / Assisted Proposals / 依赖链），技术用户入口 |

### 4.1 Activity Stream 事件分级（冻结：Event Log，不是 Notification Center）

| 等级 | 行为 | 事件示例 |
|------|------|---------|
| 一级事件 | 自动展开提示（用户需要知道） | Production finished / Modification applied / Import completed |
| 二级事件 | 只进入历史，不打扰 | audio segment 15 generated / scene asset cached |

冻结原则：**Activity Stream is Event Log, not Notification Center**——不是任何事件都弹。

### 4.2 Area Availability（导航能力状态，冻结）

**Workflow Capability State，不是 Navigation Mesh。**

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

优先级：Attention > Active > Available > Locked。

进入 Locked Area：不打开 Area，显示前置条件提示（如"场景确认后可用"），并可由工作台 Attention Routing 引导。

## 5. Pending 处理流（三件套）

| Pending | 展示处 | 处理权 | 处理动作 |
|---------|--------|--------|---------|
| pending_scene_proposals | 工作台计数 + 场景管理列表 | 场景管理 | Review → Accept |
| pending_modifications | 工作台计数 + 修改管理 Proposed Changes | 修改管理 | Review → 批准 / 拒绝 |
| pending_corrections | 工作台计数 + 修改管理 Proposed Changes | 修改管理 | Confirm / Reject |

工作台只显示计数与入口；所有处理动作在所属 Area 完成。

### 5.1 Pending Attention Routing（点击行为冻结）

**Workbench 不拥有数据，只提供 Attention Routing。**

```
点击 Pending Action
        ↓
目标 Area
        ↓
filter: pending=true
focus: first unresolved item
```

- 不是"点击卡片 → 打开详情"
- **Pending Action navigation MUST preserve destination context**：

```
工作台: "3 scenes waiting"
        ↓
场景管理: sceneFilter=pending / selectedScene=null（定位到第一个未决项）
```

## 6. 状态语言与反馈矩阵

| 场景 | 呈现 |
|------|------|
| LLM 生成中（脚本/大纲/场景/候选） | 按钮转圈 + 文案"生成中（LLM 约 10~30 秒）…" |
| Import 中 | 阶段 + 已耗时（C-086-B，阶段来自真实执行状态） |
| Produce Video 中 | 按钮转圈 + 全局状态条"Render 进行中"（点击 → 制作交付） |
| audio 部分失败 | 明细（n/m 章节 + 失败章节）+ 重试按钮（如实显示，非"失败"） |
| 上游失效（stale） | "当前基于 Timeline v2，存在 v3 [查看差异] [基于当前版本重新制作]"（非错误弹窗；Regenerate 语义冻结） |
| 批准修改后 | 停留当前页；Notice + 全局状态条承载重生成进度 |

## 7. 与后续产物的接口

- **Wireframe**：本文件的六段式 → 每 Area 线框；三个闭环 → 断点行为（lg 以下折叠规则）
- **GUI Refactor**：本文件 + IA §5.2（pending_modifications 契约）为改造输入；不直接改 App.tsx

## 8. 审查记录（2026-08-06 用户审查：通过 + 补 5 边界）

| 审查项 | 裁决 | 修订位置 |
|--------|------|---------|
| Scene Status 状态集 | 补 Draft / Pending Review / Accepted / Outdated / Regenerating（不只 Pending/Done） | ✅ §2.1 |
| Mutation Request ≠ Proposal | 三层对象模型：Request（意图）→ Proposal（候选+impact）→ Timeline Mutation；批准的是 Proposal | ✅ §2.2 |
| 双子域状态集 | Proposed Changes（Pending/Accepted/Rejected）/ Applied Corrections（Applied/Archived）；来源冻结 | ✅ §2.2 |
| Production 状态机 | Idle → Preparing → Running → Completed / Partial / Failed → Delivery Ready；版本维度（Current/Previous/Outdated） | ✅ §2.3 |
| Produce ≠ Regenerate | Produce=首次生产；Regenerate=基于新 Timeline Version 重建；文案"基于当前版本重新制作" | ✅ §2.3 + §6 |
| Pending Attention Routing | Workbench 只提供 Attention Routing（filter=pending + focus first unresolved）；MUST preserve destination context | ✅ §5.1 |
| Activity Stream 事件分级 | 一级（展开提示）/ 二级（只进历史）；Event Log 非 Notification Center | ✅ §4.1 |
| Forbidden Actions | 每个 Area 增加禁止行为（职责漂移防线） | ✅ §3 各 Area |
| Area Availability（Wireframe 审查补充，2026-08-06） | 导航增加 Available / Locked / Active / Attention Required + 前置条件映射 + 优先级 | ✅ §4.2 |

## 9. 待审查点（修订后）

- [ ] 三个闭环状态机 + Forbidden Actions 与代码现状一致
- [ ] 修改管理双子域（Proposed Changes / Applied Corrections）的列表形态（Wireframe 定）
- [ ] 制作交付 Quality 概要的"创建修正任务"入口表达（Wireframe 定）
- [ ] 活动流一级事件的自动展开提示触发规则（Wireframe 定）
