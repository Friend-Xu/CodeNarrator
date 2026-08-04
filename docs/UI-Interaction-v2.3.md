# CodeNarrator v2.3 — 交互设计规范（UI-Interaction-Design v2.3）

> 版本：v2.3.0 | 日期：2026-08-03 | 状态：正式冻结（边界冻结后落盘）
> 配套：docs/开发方案书_v2.md（产品愿景）→ docs/UserWorkflow-Design-v2.3.md（用户行为）→ docs/Runtime-State-v2.3.md（系统状态契约）→ **本文档（用户如何操作与观察）**
> 变更登记：docs/Spec-ChangeLog-v2.3.md

---

## 0. Boundary & Projection Principle（边界与投影原则）

### 0.1 四层位置

本文档是 CodeNarrator v2.3 规格体系第四层、最后一道防线：

```
方案书 v2.3（为什么做、产品原则）
        ↓
UserWorkflow v2.3.1（用户发生什么）
        ↓
Runtime-State v2.3.1（系统记录什么）
        ↓
UI-Interaction v2.3（本文档：用户如何操作与观察）
```

**UI 不得反向修改 Workflow / Runtime / 方案书**；任何界面需求引发的规则变更走 Spec-ChangeLog 登记。

### 0.2 文档边界（三条禁令）

- **UI 不定义业务规则，只映射 Workflow**：禁止"用户点击批准后，系统进入 approved 状态"；正确写法"用户执行确认操作，对应 Workflow 的 Approval Confirmation，Runtime 按状态转移规则更新资产状态"。
- **UI 状态不是 Runtime 状态**：UI 可显示"正在生成 / 需要确认 / 有更新 / 需要素材"；"审核中 / 编辑中 / 处理中"不得成为 Runtime 状态（A-004 / Runtime Rule-3）。
- **UI 不拥有状态机、不修改 Workflow**：展示层派生自 Runtime 视图，动作层只发 Workflow 意图。

### 0.3 UI Projection Principle（投影原则）

```
Runtime State
      ↓
UI Projection（转换层）
      ↓
Interaction Component
```

- **投影是只读的**：UI 不计算 stale / rewrite_requested 等派生状态——消费投影，不自己算
- **投影确定性**：同一 Runtime 视图 → 同一投影（与 Derived State 的 deterministic/rebuildable 同构）
- **写操作只经 Workflow 动作接口**：UI 动作 → Workflow 意图（产生 Proposal / 变更请求）→ Runtime 转移；无直写
- 投影规则表见附录 B

### 0.4 M 标记

视图与组件带 M 标记（M1 承载 / M2+ 承载）；M1 范围见第 8 章。

---

## 1. UI Architecture Model（UI 架构模型）

### 1.1 Creator Workspace = 上下文，不是页面（写死）

Creator Workspace 是项目上下文的总称，不是某个页面。产品只有一个工作空间，内部按视图切换。

```
Creator Workspace（项目上下文）
    ├── Overview        事项驱动：项目状态 + 待处理事项
    ├── Step Review     内容驱动：脚本步审阅与反馈
    └── Scene Preview   观察驱动：单步画面观察
```

### 1.2 Application Shell（壳层，不算页面）

```
Application Shell
├── Project Switcher   项目切换（列表/最近项目）
├── Project Create     新建项目（来源选择：GitHub / Markdown / 文本）
└── Creator Workspace  项目上下文（三视图）
```

- 项目切换与新建是壳层能力，不属于三视图
- M1 单项目进行中时，Shell 提供返回项目列表的出口

### 1.3 双驱动入口（写死）

- **事项驱动**（Overview）：入口跟随用户当前任务状态——待处理的 MaterialRequest、待选择的 Proposal、项目状态地图
- **内容驱动**（Step Review）：脚本阶段的步审阅
- **观察驱动**（Scene Preview）：单步画面观察

入口跟随**用户当前任务状态**，不按资产类型。用户旅程：素材收集（Overview 处理素材请求）→ 大纲候选（Overview 出现提案卡）→ 脚本（Step Review）→ 预览（Scene Preview）。

### 1.4 布局结构

- **Application Shell 三区**（2026-08-04 冻结，C-038）：
  - **Left：Navigation**（垂直导航——空间结构，**非流程阶段映射**）
  - **Center：Primary Workspace**（视图内容区）
  - **Right：Context / Review / Detail**（ActivityStream 常驻右列）
- 每个视图 = **视图内容区** + **常驻右列 ActivityStream**（F3）
- 早期"18/52/30 三栏"草案被本结构取代（2026-08-03 冻结）；分区比例不冻结，由实现决定
- **Non-goal（C-038）**：导航项不得映射为流程阶段（禁止 ①素材→②脚本→③场景→④声音→⑤导出 式编号与顺序），导航是空间不是流程

---

## 2. Information Architecture（信息架构）

### 2.1 结构

```
Application Shell
│
├── Project Switcher / Create
│
└── Creator Workspace
        │
        ├── Overview
        │       ├── 项目状态地图（资产状态卡，无箭头）
        │       └── 待处理事项区（MaterialRequest 卡 / Proposal 卡嵌入）
        │
        ├── Step Review
        │       └── StepCard 流 + Preview Canvas（选中步联动）
        │
        └── Scene Preview
                └── Preview Canvas（单步）+ 素材需求显示
                │
                └── 常驻右列：ActivityStream（跨视图）
```

### 2.2 视图切换

项目上下文内导航（三视图 + 返回项目列表）；视图间切换不丢失会话状态（Session Snapshot 承载）。

### 2.3 页面归属表

| 视图 | 承载的 Workflow 行为 | 不承载 |
|------|---------------------|--------|
| Overview | 3.1 素材导入（请求处理）、3.2 知识摘要、3.3 大纲候选、项目状态 | 步审阅 |
| Step Review | 3.5 步审阅、4 修订工作流（请求入口）、8 确认模型（步级） | 素材请求 |
| Scene Preview | 3.6 场景预览、素材需求显示 | 场景编辑（M4） |

---

## 3. M1 Views Specification（M1 三视图规格）

### 3.1 Overview（事项驱动）

- **项目状态地图**：资产状态卡（素材/知识/大纲/脚本/场景），显示 draft/approved + 派生标记（stale 等投影）；**无流程箭头**（资产可回溯，不表示流水线）
- **待处理事项区**：嵌入 MaterialRequest 卡与 Proposal 卡（Creation Proposal：大纲候选 / 素材请求）；大纲候选前先选版式（A-008：OutlineStyleCard，无默认必须选）
- 允许：查看状态、处理素材请求、选择大纲、查看知识摘要
- 禁止：步审阅、场景操作、主动 AI 洞察（Dashboard 洞察卡已砍出 M1）

### 3.2 Step Review（内容驱动——审阅器，不是编辑器，写死）

```
StepCard 流（每步一张卡）
    ├── Narration Preview（文案预览，只读）
    ├── Visual Intent（画面意图，只读——key_message + visual_hint + 场景类型
    │    [Matrix 默认 + 变体降级] + 依据事实数，投影自 A-009 字段）
    ├── Duration Estimate（时长估算，只读）
    └── Actions: [Request Revision] [Approve]
```

- **M1 无直接内容编辑（F2）**：无 textarea / input / slider；任何修改进入 **Revision Request Flow**（5.1），不在卡片内联编辑
- 批准：draft → approved（对应 Workflow 8 确认模型；已确认步被修改范围波及时显示"待确认重写"投影）
- 布局：卡片流 + Preview Canvas（选中步联动预览）+ 常驻右列 ActivityStream
- **画布联动**：场景资产记录生成步（generated_from 边 step_id，C-035 溯源）；选中步 = 该步场景 → 真实场景 HTML，否则 → 步意图预览（场景类型/视觉提示/要点，确定性投影，不产假画面）
- 禁止：直接编辑 narration、直接改 Scene IR、Timeline

### 3.3 Scene Preview（观察驱动——单步观察，写死）

- 单步预览（选中 step → 该步画面），**无 Timeline / 无全片时间线**
- 生成门控：场景缺失 / 失效 / 不属于选中步 → 可「为 Step X 生成场景」（单场景资产按步覆盖，C-036 重新确认）；该步已有场景 → 走修订流不重复创建
- 素材需求显示：场景引用的资产缺失时显示需求状态（投影自 AssetRequirement 视图）与处理入口
- 禁止：拖动画面、修改节点、调整布局（= M4 Scene Designer）；M1 的反馈入口是 [Request Revision]（经 5.1），不是画面直接操作

---

## 4. Workflow-Runtime-UI Mapping（映射矩阵）

### 4.1 映射规则

- 矩阵是本文档与前三份文档的**桥**：每个组件必须至少一行；每个 Workflow 行为有 UI 承载或标注"M1 无 UI 承载"（❌）
- M1 矩阵见附录 A；本表为代表性映射：

| User Intent（用户意图） | Workflow | Runtime Entity | UI Component | M1 |
|------------------------|----------|----------------|--------------|----|
| 提交素材 / 使用示意 / 跳过 | WF-5 | AssetRequirement / MaterialRequest | MaterialRequestCard | ✅ |
| 修改脚本（反馈） | WF-4 | Proposal（Revision） | ChangePreviewPanel | ✅ |
| 批准步骤 | WF-8 | Artifact Transition（draft→approved） | StepCard | ✅ |
| 查看生成过程 | Session | Execution Event | ActivityStream | ✅ |
| 选择大纲 | WF-3 | Proposal（Creation） | OutlineStyleCard + 大纲提案卡（A-008） | ✅ |
| 确认高风险操作 | WF-8 | Approval Transaction | 确认 Dialog（两段式） | ✅ |
| 修改章节 | WF-4 | Revision Scope（chapter） | — | ❌（M3） |
| Restore | WF-9 | Version Pointer | — | ❌（M2+） |
| 场景直接编辑 | WF-3.6 | selection_origin=user | — | ❌（M4） |

### 4.2 术语统一

UI 不制造新概念：Proposal / MaterialRequest / AssetRequirement / stale 等全部沿用 Runtime 术语；"候选 / 提案 / 建议"在 UI 层统一为 **Proposal** 的呈现形态。

---

## 5. Interaction Patterns（交互模式）

### 5.1 Revision Request Pattern（修订请求，对应 WF-4）

```
用户在 StepCard 发起 [Request Revision]
        ↓
浮层输入（意图 + 约束，如"更像 YouTube 风格" / "缩短"）
        ↓
Candidate Generation（LLM 产候选：old/new 对照 + 约束检查结果，A-007）
        ↓
Change Preview（影响范围投影：该步 scene/audio/subtitle…）
        ↓
确认 → 产生 Revision Proposal → 应用 → 新版本
```

- 输入是**修订请求**，不是编辑框；浮层不持久化为对话
- **候选生成（A-007）**：意图 → LLM 只产候选（不落盘），随 Proposal 展示 old/new 对照与 validation 结果；提案不携带模型内部评价（无 confidence / ai_reason）
- **ProposalCard 禁止项**（C-018/C-020/C-022）：不显示 AI 评分 / confidence / ranking / 推荐指数——只显示候选内容、来源、影响范围、确认按钮
- **禁止项**（防止架构破坏的快捷路径）：
  - 禁止将用户输入直接写入 Artifact content
  - 禁止将 LLM 输出直接替换当前版本
  - 禁止跳过 Proposal → Approval
- 已确认步被波及时：显示"待确认重写"投影，需用户确认才执行

### 5.2 Approval Pattern（确认，对应 WF-8）

```
Proposal 呈现（卡片）
    ├── 接受（Accept）
    ├── 拒绝（Reject，可附理由/新要求）
    └── 附修改要求（Modify Request）
```

- 高风险操作（出片/锁定素材）：两段式——propose 卡片 → apply 确认分离

### 5.3 Material Pattern（素材，对应 WF-5）

```
素材需求活跃（AssetRequirement 投影）
        ↓
MaterialRequestCard
    ├── 上传 human 素材（必须确认）
    ├── 使用 AI 示意（默认可用、可替换）
    └── 跳过（占位符渲染，请求保持 open）
```

### 5.4 禁止模式（写死）

- ❌ 聊天框 / 全局输入框（Agent Activity 取代 Chat，12 条原则）
- ❌ 直接内容编辑（M1 无直接编辑）
- ❌ 流程箭头导航（无流水线）
- ❌ 文件/路径/JSON 暴露（用户零工程操作）

---

## 6. Component Specification（组件规格）

每个组件五段式：Purpose / Input Runtime Data / Display Derived State / Allowed Action / Forbidden Action。

### 6.1 ProposalCard

| 段 | 内容 |
|----|------|
| Purpose | 呈现系统提案供用户确认（Creation / Revision / Approval Transaction 统一形态） |
| Input | Proposal（会话态：target / change_summary / scope / impact_set） |
| Display | 变更摘要、影响范围（Change Preview 投影） |
| Allowed | 接受 / 拒绝（附理由）/ 附修改要求；两段式 apply 确认 |
| Forbidden | 直接应用（绕过确认）；展示 Agent 思考过程 |

### 6.2 MaterialRequestCard

| 段 | 内容 |
|----|------|
| Purpose | 呈现资产需求（依赖缺失事件）的三个动作 |
| Input | AssetRequirement 视图（asset_id / description / status / referenced_by） |
| Display | 需求描述、来源状态（requested）、引用它的场景 |
| Allowed | 上传（必须确认）/ 使用示意 / 跳过 |
| Forbidden | 修改素材池内容（经资产动作，不直写）；阻塞场景生成 |

### 6.3 StepCard

| 段 | 内容 |
|----|------|
| Purpose | 步审阅的最小单元（审阅器，非编辑器） |
| Input | script step 投影（narration / purpose / visual_hint / duration_sec + step.status） |
| Display | draft / approved 投影；派生标记：stale、rewrite_requested（"待确认重写"） |
| Allowed | [Request Revision]（进入 5.1）、[Approve] |
| Forbidden | 直接编辑 narration；直接修改 Scene IR；拖动排序（M2+） |

### 6.4 ChangePreviewPanel

| 段 | 内容 |
|----|------|
| Purpose | 修改确认前展示影响范围（Change Preview，Workflow 4.3） |
| Input | Impact Set（3.4 计算：受影响资产清单 + 再生成范围）+ payload（old/new 对照 + validation 结果，A-007/C-022） |
| Display | 受影响资产列表、范围（step/chapter/document）+ 候选对照（old → new）与 validation 徽章（pass / warn / checked） |
| Allowed | 确认 / 取消 / 重新生成候选 |
| Forbidden | 修改影响集（只读投影） |

### 6.5 PreviewCanvas

| 段 | 内容 |
|----|------|
| Purpose | 单步画面预览（Scene IR 渲染产物） |
| Input | preview 资产（scene 渲染 HTML）投影；素材缺失时的占位符状态 |
| Display | 三种状态投影：① 真实场景（场景属于选中步：generated_from 边 step_id 匹配）→ 场景 HTML；② 步意图预览（场景未生成/不属于选中步）→ 场景类型（Matrix 默认 + 变体降级）+ visual_hint + key_message + 时长（确定性投影，不产假画面）；③ Ready / Rendering / Stale / Error |
| Allowed | 选中步切换；触发 [Request Revision] |
| Forbidden | 画面直接操作（拖动/编辑/布局——M4）；Timeline |

> 联动依据（C-035 溯源）：场景资产 generated_from 边携带 step_id——场景属于哪一步可查；
> 旧资产缺省 "?"（视为不属于任何步 → 意图预览）。

### 6.6 ActivityStream（跨视图常驻区域）

| 段 | 内容 |
|----|------|
| Purpose | **System Observation Plane（系统观察面）**——展示系统行为事件，非对话历史、非聊天 |
| Input | Execution Event 投影（派生自 Runtime 实体变化） |
| Display | 事件流：GenerationStarted / ProposalCreated / MaterialRequested / ValidationCompleted / VersionCreated / SessionResumed / ErrorOccurred |
| Allowed | 观察、按需展开 |
| Forbidden | 承担用户输入；替代反馈机制；显示 Agent thought / Chain of Thought |

位置：所有视图的常驻右列（F3）；不放在底部（底部会退化成聊天窗口）。

---

## 7. Design System Boundary（设计系统边界）

### 7.1 视觉语言（已冻结 2026-08-03）

- Swiss Internationalism + Light IDE + AI Creative Workspace
- Background `#F8F9FC`；Surface 玻璃卡片（rgba(255,255,255,0.75) + blur(12px) + border rgba(255,255,255,0.4) + radius 12px）
- Primary `#6366F1`（主按钮/选中/AI 提示）；Secondary `#8B5CF6`（Agent 活动/AI 生成）
- Text Primary `#111827` / Secondary `#6B7280`
- **M1 呈现比例：16:9 横屏**（预览画布/场景渲染/导出默认；比例属 renderer/UI 层默认配置，Scene IR 不含比例字段；竖屏变体 M2+）

### 7.2 状态色投影语义

| Runtime 状态 | UI 投影色 |
|--------------|-----------|
| Artifact Lifecycle：draft / approved | 灰 / 紫 |
| Derived：stale / rewrite_requested | 红 / 琥珀警告 |
| Execution（任务级/系统级） | 临时显示（黄/深红），不持久化 |

### 7.3 Implementation Baseline（只冻结这么多）

- ✅ React + Vite + TypeScript + Component-based architecture
- ❌ Tailwind / shadcn / Zustand / React Query 等具体技术栈——归 Implementation Plan，不进规格

---

## 8. M1 Implementation Boundary（M1 实现边界）

**M1 做**：

```
✅ Application Shell（项目切换 + 新建）
✅ Creator Workspace 三视图：Overview / Step Review / Scene Preview
✅ 五组件：ProposalCard / MaterialRequestCard / StepCard / ChangePreviewPanel / PreviewCanvas
✅ ActivityStream 常驻右列（系统事件投影）
✅ React + Vite + TypeScript
✅ Workflow 映射矩阵（附录 A）
```

**M1 不做**：

```
❌ Timeline Editor（M2 随音频引入）
❌ Scene Editor（M4）
❌ Knowledge Graph（M2+）
❌ Agent Dashboard / 主动洞察（M2+）
❌ Full Video Editor
❌ 直接内容编辑（M3+）
❌ Restore UI（M2+）
```

---

## 9. Appendix

### A. Mapping Matrix（完整映射矩阵）

| User Intent | Workflow 章节 | Runtime Entity | UI Component | M1 |
|------------|---------------|----------------|--------------|----|
| 新建项目 / 选素材来源 | WF-3.1 | workspace / material | Shell（Project Create） | ✅ |
| 提交素材 / 使用示意 / 跳过 | WF-5 | AssetRequirement / MaterialRequest | MaterialRequestCard | ✅ |
| 查看知识摘要 | WF-3.2 | knowledge | Overview（摘要区） | ✅ |
| 选择大纲 / 附修改要求 | WF-3.3 | Proposal（Creation） | ProposalCard | ✅ |
| 步审阅 / 批准 | WF-3.5 / WF-8 | step（draft→approved） | StepCard | ✅ |
| 修改脚本（反馈） | WF-4 | Proposal（Revision） | ChangePreviewPanel + Revision 浮层 | ✅ |
| 单步预览 | WF-3.6 | preview | PreviewCanvas | ✅ |
| 处理素材需求（场景内） | WF-5 | AssetRequirement | MaterialRequestCard（嵌入） | ✅ |
| 高风险操作确认 | WF-8 | Approval Transaction | ProposalCard（两段式） | ✅ |
| 查看生成过程 | WF-9.3 | Execution Event / Session | ActivityStream | ✅ |
| 修改章节 | WF-4 | Revision Scope（chapter） | — | ❌ M3 |
| 全文重写 | WF-4 | Revision Scope（document） | — | ❌ M3 |
| Restore | WF-9.2 | Version Pointer | — | ❌ M2+ |
| 场景直接编辑 | WF-3.6 | selection_origin=user | — | ❌ M4 |
| 时间线操作 | — | Timeline 数据 | — | ❌ M2 |

### B. Projection Examples（投影示例）

```json
// Runtime 视图（step 投影输入）
{
  "step_id": "n_003",
  "status": "approved",
  "derived": { "stale": true, "rewrite_requested": true }
}
```
```
// UI 投影
StepCard n_003
✓ Approved    ⚠ 待确认重写（被修订提案覆盖，需确认）
```

```json
// Runtime 视图（素材池派生）
{
  "asset_id": "asset_001",
  "description": "Claude Code 设置页面截图",
  "status": "requested",
  "referenced_by": ["scene_003"]
}
```
```
// UI 投影
MaterialRequestCard
"Claude Code 设置页面截图"（场景 scene_003 需要）
[上传] [使用示意] [跳过]
```

```json
// Runtime 视图（Proposal 会话态，A-007/C-022）
{
  "proposal_id": "p_123",
  "type": "revision",
  "target": { "artifact_id": "script", "step_id": "n_003", "field": "narration" },
  "change_summary": "narration 改写：更像 YouTube 风格",
  "impact_set": ["scene_003", "audio_003", "subtitle_003"],
  "payload": { "old_value": "…", "new_value": "…" },
  "validation": {
    "entity_integrity": "pass", "numeric_integrity": "pass",
    "length_check": "pass", "style_check": "warn",
    "source_constraint": "checked"
  }
}
```
```
// UI 投影
ProposalCard p_123（修订）
narration: "…" → "…"
validation：实体✓ 数字✓ 长度✓ 风格⚠ 源约束已检查
影响：scene_003 / audio_003 / subtitle_003
[接受] [拒绝] [附修改要求] [重新生成候选]
```
