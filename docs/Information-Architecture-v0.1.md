# CodeNarrator — Information Architecture v0.1

> 日期：2026-08-06 | 状态：**ACCEPTED**（用户审查通过，APPROVED WITH MINOR REVISIONS 已修）
> 上位模型：docs/Workflow-Model-v0.1.md（ACCEPTED）
> 层级：Workflow Model → **Information Architecture** → Interaction Specification → Wireframe/UI
> 本文件回答：Area ownership / Data projection / Entry point / Exit transition / Pending ownership——不是"有哪些页面"。

## 1. 结构总览

```
CodeNarrator Workspace

Global:
 ├── 顶部条（Logo / 项目切换 / 导入 / 设置）
 ├── Assistant（右侧常驻）
 ├── Activity Stream（底部折叠）
 └── 系统内部（Drawer，治理证明层）

Workspace Areas（5）:
 1. 项目工作台  — Pending Action Aggregation
 2. 故事蓝图    — Narrative Intent
 3. 场景管理    — Scene Decision
 4. 修改管理    — Mutation Handling
 5. 制作交付    — Production Runtime Control
```

## 2. Area 契约

### 2.1 项目工作台（Workbench）

```
Owns:
- 生产进度状态展示（repository / story / scenes / production / final）
- Pending Actions 聚合展示（三类待办计数与入口）
- 下一步动作推荐（Next-Step Navigation）

Consumes:
- deriveProgress(proj)（5 项状态投影）
- pending_scene_proposals / pending_modifications（新契约）/ pending_corrections
- 各阶段 stale / partial 状态

Produces:
- Contextual Transition（跳转对应 Area 的导航意图）

Cannot:
- 直接处理 Pending（操作在所属 Area 内）
- 不承载任何内容创作

Entry:   默认落地页 / 顶部项目切换后 / 导入完成后
Exit:    唯一 Next-Step Navigation 聚合出口（下一步推荐 → 各 Area）
Pending: 只聚合展示，不处理（Derived User Attention Model，非 Source of Truth）
```

### 2.2 故事蓝图（Narrative Intent）

```
Owns:
- Story Blueprint（章节 → 节点：hook / payoff / narration / visual）
- Intent Check（规则冲突检查 + 重新生成）
- 创作方向（预设摘要一行 + [调整方向] 展开 + Intent Diff 预览）

Consumes:
- proj.review（章节节点投影）
- proj.consistency（规则冲突）
- proj.preset + /api/script/presets（预设列表）

Produces:
- Story Blueprint candidate update（预设变更 → Plan Axes 重跑 → 脚本候选重新生成）
- Intent consistency result

Cannot:
- 不显示/不编辑生产状态细节
- 创作方向默认折叠（一行"当前方向：xxx [调整方向]"），不展开 16 组参数

Entry:   主导航 / 工作台"去故事蓝图"（story 未就绪时）
Exit:    故事就绪 → 场景生成能力就绪（不自动跳转，状态自愈）
Pending: 无
```

### 2.3 场景管理（Scene Decision）

```
Owns:
- 场景提案确认（pending_scene_proposals 列表，逐条 Accept）
- 场景卡表格（章节分组 / 状态筛选）
- 场景详情面板（标签页：视觉 / 配音 / 状态；含章节音频试听）

Consumes:
- pending_scene_proposals
- proj.scene_plan（章节 → 步骤 → 场景状态）
- proj.production.audio（试听章节）

Produces:
- scene decision result（acceptSceneProp → scene 资产版本，供 Production 消费；非 Timeline Version——ADR-001）

Cannot:
- 编辑 timeline / 直接改内容
- 不承接修改请求（修改走修改管理）
- 场景内容由 AI 产候选、人工确认（无直接生成）

Entry:   主导航 / 工作台"确认场景"（有 pending 时）
Exit:    场景全确认 → 生产链就绪（工作台推荐"开始制作"）
Pending: pending_scene_proposals 的唯一处理场
```

### 2.4 修改管理（Mutation Handling）

```
Owns:
- Mutation Flow 处理场，分两个子域（统一 Flow，不统一生命周期）：

  ├── Proposed Changes（待决提案）
  │     User Intent / Quality Signal 来源的 Mutation Proposal
  │     （request → proposal → accept → version++）
  │
  └── Applied Corrections（已应用修正）
        Timeline Adjustment（detected → confirmed → patch applied）

- 新建 Mutation Request 入口（意图 → 提案）

Consumes:
- pending_modifications（新契约，= pending Mutation Proposal projection）
- pending_corrections（corrections.pending）
- corrections.applied

Produces:
- 批准 / 拒绝 → Timeline vN+1 → Production Job started（全局状态更新，不跳转）

Cannot:
- 直接编辑内容（无直接编辑；用户输入禁止直接写入 Artifact）
- 不处理场景提案（场景确认在场景管理）

Entry:   主导航 / 工作台待办 / Assistant modification_request（跳转 + 预载 Proposal）
         / 制作交付 Quality Issue（创建修正任务）/ Story Blueprint Request Revision
Exit:    批准后停留当前上下文（进度由全局状态条承载）
Pending: pending_modifications + pending_corrections 的唯一处理场
```

### 2.5 制作交付（Production Runtime Control）

```
Owns:
- Production Pipeline 状态与控制（audio → timeline → render → final；Produce / Regenerate）
- 音频试听（默认折叠）
- 字幕预览（只读）
- Final Output（生成 / Preview / Open Folder）
- Quality 概要（采集 + 计数）——**Quality Summary = Production Observation；Mutation Handling remains Modification ownership**（质量结果属于生产观察，质量导致的变更属于修改管理）

Consumes:
- proj.production（四阶段状态 + audio 章节 + final content）
- proj.timeline（字幕轨）
- proj.quality（report 概要）
- /api/script/production/state（prodState，独立拉取）

Produces:
- 生产动作（produceVideo / composeFinal / collectQuality）
- Quality Issue → Mutation Flow（Contextual Transition 出口：创建修正任务）

Cannot:
- 编辑 timeline / 内容（不经修改管理直接改）
- 不处理场景提案 / 修改提案

Entry:   主导航 / 工作台"开始制作" / 全局状态条点击（长任务观察）
Exit:    Quality Issue → 修改管理（唯一 Contextual Transition 出口）
Pending: 无直接 Pending（质量发现的问题转交修改管理）
```

## 3. 全局组件

| 组件 | 位置 | 职责 | 冻结依据 |
|------|------|------|---------|
| 顶部条 | 顶部 | Logo / 项目切换（WF8）/ 导入（WF1）/ 设置（⚙ 入口：项目设置/应用设置/版本信息） | 设置不进主导航（用户裁决） |
| Assistant | 右侧常驻 | **三动作冻结**：Why? / What changes? / Proceed?（对应 Explain / Suggest / Execute 三层级——未来 Agent UX 基础）+ 聊天；意图捕获入口（modification_request → 修改管理预载）；action_request → 治理审批流 | C-076（唯一 AI 入口） |
| Activity Stream | 底部折叠条 | 系统事实记录（Import completed / Scene accepted / Modification applied / Render finished）；不含 Agent 思考/推理链/对话。**Collapsed by default in normal workspace mode；Expanded when new events occur or user requests history**（默认高度/动画不冻结，Interaction Spec 定） | C-085（事实记录 ≠ 对话）+ 用户裁决（Workspace Global，不绑定 Workbench） |
| 系统内部 | Drawer | Agent Context / 质量信号 raw / Assisted Proposals / 依赖链 | C-076（隐藏证明层，非删除） |

## 4. Navigation Contract

### 4.1 允许：Contextual Transition（任务连续性跳转）

| 来源 | 条件 | 目标 |
|------|------|------|
| 工作台 | Pending Action / 下一步推荐 | 任意 Area |
| Assistant | modification_request 响应 | 修改管理（预载 Proposal） |
| 制作交付 | Quality Issue（创建修正任务） | 修改管理 |
| 全局状态条 | 长任务进行中点击 | 制作交付 |

### 4.2 禁止：Navigation Mesh（自由导航跳转）

- Story ↔ Production、Production ↔ Scene、Scene ↔ Modification 等互相快捷入口
- 每个 Area 不得互相成为快捷入口

### 4.3 例外

- **Assistant contextual links 不算导航捷径**（不属于 Navigation Mesh）：如"为什么视频变这样？ → 查看 Production Version"是上下文解释，不是导航
- 全局状态条点击 → 制作交付（长任务观察）是任务连续跳转，允许

### 4.4 不变式

- 工作台 = 唯一状态汇总入口 + 唯一下一步推荐入口，非所有操作入口
- Accept 后不自动跳转（修改管理批准 → 全局状态条承载重生成进度）
- 无环导航、无重复入口

## 5. Data Projection 契约

### 5.1 Pending Actions 三件套（Derived User Attention Model）

| 字段 | 状态 | 语义 |
|------|------|------|
| `pending_scene_proposals` | 已有 ✓ | 场景提案待确认 |
| `pending_corrections` | 已有 ✓（corrections.pending） | 时间修正待确认 |
| `pending_modifications` | **新增** | C-083 Mutation Proposal 待确认（= pending Mutation Proposal projection；C-083 实际有 draft/proposed/rejected/applied 等态，投影只含 actionable pending） |

- 只包含 **Actionable Pending State**（用户现在需要处理什么），不包含全部历史
- Derived 非 Source of Truth：只投影不产生新状态（C-085/C-087 一致）

### 5.2 变更点（GUI 重构前必须完成）

**`pending_modifications` 加入 script workspace projection**：
- 现状：C-083 proposal 只在 Dialog 打开时获取（App.tsx:779-793 `openModification`），不在 `/api/script/workspace` 投影中
- 若不补：修改管理 Area 无列表数据源 → C-083 再次孤立为 Dialog（IA 冻结的核心动机）
- 涉及：script runtime projection 层（src/services/script.py 投影聚合处）+ 契约测试

### 5.3 Area 数据权限边界（Area owns data presentation, not data ownership）

```
Story   可显示生产影响提示，不能编辑 Production
Scene   可引用 Story
Modification 可产生 Timeline 更新
Production   消费 Timeline
```

- 反向依赖禁止
- 与 C-057/058/059 治理投影（只解释不行动）一致

## 6. 设置入口（Beta 最小壳，不扩展）

顶部 ⚙ 入口（不进主导航）：

```
Settings
├ Application — 产品信息（CodeNarrator 定位说明）
├ Project     — Source（输入源）/ Preset（创作方向）
└ About       — Version（Beta）
```

对应现状 SettingsPanel（App.tsx:241-272），不新增设置项（Theme/Model 等不承诺）。

## 7. 后续产物

1. **Interaction Specification v0.1**（用户如何操作——每 Area 的六段式操作序列 + 三个核心闭环）
2. Wireframe（界面布局——每 Area 的线框与断点行为）
3. GUI Refactor（契约驱动改造 App.tsx，不直接改代码）

## 8. 审查记录（2026-08-06 用户裁决：APPROVED WITH MINOR REVISIONS）

| 审查项 | 裁决 | 修订 |
|--------|------|------|
| Workbench Exit 措辞 | 改"唯一 Next-Step Navigation 聚合出口" | ✅ 已修（§2.1） |
| 故事蓝图 Produces | Area 不产生动作，产生 Narrative Projection | ✅ 已修（§2.2） |
| 场景管理 Produces | "scene decision result"（非 Timeline Version） | ✅ 已修（§2.3） |
| 修改管理子域 | Proposed Changes / Applied Corrections（统一 Flow 不统一生命周期） | ✅ 已修（§2.4） |
| 制作交付 Quality | Quality Summary = Observation；Mutation = Modification ownership | ✅ 已修（§2.5） |
| Assistant 三动作冻结 | Why?/What changes?/Proceed?（Explain/Suggest/Execute） | ✅ 已修（§3） |
| Activity Stream | 不冻结默认高度/动画（Collapsed default / Expanded on events） | ✅ 已修（§3） |
| Navigation 例外 | Assistant contextual links 不算导航捷径 | ✅ 已修（§4.3） |
| pending_modifications 语义 | = pending Mutation Proposal projection | ✅ 已修（§5.1） |
| 设置入口 | Beta 最小壳 Application/Project/About，不扩展 | ✅ 已修（§6） |
| Quality Issue 表达 | "创建修正任务"（非"跳去修改"） | ✅ 已确认（§2.5 Entry） |
