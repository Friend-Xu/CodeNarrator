# CodeNarrator v2.3 — 规格变更日志（Spec-ChangeLog v2.3）

> 日期：2026-08-03 | 目的：规格变更的唯一登记通道与销账记录
> 范围：方案书 / UserWorkflow-Design / Runtime-State 三份规格文档
> 规则：任何冻结规则变更必须先登记本表（或 Workflow 文档第 1 章修订登记表），形成共识后落回对应文档；实现侧变更走 docs/Implementation-Alignment-v2.3.md

---

## 一、已登记修订（Workflow 文档第 1 章同步引用）

| 编号 | 标题 | 类型 | 涉及文档 | 状态 |
|------|------|------|----------|------|
| A-001 | Asset Reference Validation（素材引用校验） | 规则修订 | 方案书第七章 / Workflow 第 5 章 / Runtime-State | ✅ 已同步（落回：方案书 7.438） |
| A-002 | Schematic Confirmation（示意确认分级） | 规则修订 | 方案书 4.1 / Workflow 第 5 章 / UI | ✅ 已同步（落回：方案书 4.1） |
| A-003 | Duration Revision Scope（时长修改范围） | 规则修订 | 方案书 M8 / Workflow 第 4 章 / UI | ✅ 已同步（落回：方案书 7.370） |
| A-004 | Artifact State Clarification（状态模型澄清） | 规则澄清 | 方案书第七章 / Runtime-State / UI | ✅ 已同步（落回：方案书 7.364） |
| A-005 | Asset Generalization（素材泛化 + Scene Asset Reference Rule） | 规则修订 | 方案书 M1 素材收集 / 第七章 / Workflow 第 5 章 / Runtime-State | ✅ 已同步（落回：方案书 5.2 M1 + 7.438） |
| A-006 | Dependency Graph Clarification（固定类型依赖图） | 表述修正 | 方案书第七章 / Workflow 第 6 章 / Runtime-State | ✅ 已同步（落回：方案书 7.368） |
| A-007 | Revision Candidate Generator（修订候选生成器） | 规则修订 | Runtime-State §5.1 / UI-Interaction §5.1+6.4 / Workflow 第 4 章 | ✅ 已同步（落回：Runtime-State 5.1 + UI-Interaction 5.1/6.4） |

## 二、审计发现（三文档一致性审计，2026-08-03）

### 实质修正

**C-001 三类状态正式命名（术语统一）**

```
现状: 方案书 7.364 "系统状态（stale 派生）"；
      Runtime 4.2/4.3 分列 Task State / System State
目标: 三类状态正式命名——
      Artifact Lifecycle State（draft | approved）
      Derived State（stale / rewrite_requested / asset_requirement，计算视图）
      Execution State（任务级 idle/running/waiting + 系统级 normal/error，会话承载）
      "系统状态"一词废弃；方案书改"派生状态"；Runtime 4.x 重组为
      Execution State 两个子级
类型: 术语统一 | 涉及: 方案书第七章 / Runtime-State 4.x | 状态: ✅ 已同步（方案书 7.364 + Runtime 4.2/4.3）
```

**C-002 依赖链修正 + 主生成链 ≠ 完整引用图**

```
现状: 方案书 7.368 链为 material→outline→script→…（漏 knowledge），
      "固定树"表述不准确
目标: ① 链补 knowledge：material→knowledge→outline→script→
      scene→{audio,subtitle}→render
      ② 固定类型依赖图 = 主生成链，≠ 完整引用图（scene 另引用 asset）
      ③ 非资产依赖（template/design token，renderer 私有配置）变更 →
         重渲染而非失效传播（资产状态不变）
类型: 表述修正 | 涉及: 方案书第七章 / Runtime-State 2.3 | 状态: ✅ 已同步（方案书 7.368 + Runtime 2.3）
```

### 愿景标注（不改规则，只标粒度）

**C-003 方案书 4.2 主流程"全文重写（保语气统一）"**

```
现状: 4.2 演示流程含全文重写，与 Freeze-5（M1 字段级）表面冲突
目标: 标注"愿景级：全文重写为 M3 能力；M1 只做步级字段级修改
      （UserWorkflow 4.2）"
类型: 愿景标注 | 涉及: 方案书 4.2 | 状态: ✅ 已同步（方案书 4.2）
```

**C-004 设计原则 #1"改一句 → 全局重写保持语气统一"**

```
目标: 加注——全文重写是 M3 文档级操作；M1 步级修改优先（UserWorkflow 4.2）
类型: 愿景标注 | 涉及: 方案书 3.1 | 状态: ✅ 已同步（原则 #1）
```

**C-005 4.3 布局与 M7 模块定义中的 Timeline**

```
目标: 标注愿景层——M1 实施无 Timeline（评审 Freeze-6），随音频 M2 引入，
      详见 UI-Interaction 文档
类型: 愿景标注 | 涉及: 方案书 4.3 / 5.2 M7 | 状态: ✅ 已同步（4.3 Timeline + M7 形态）
```

**C-009 M4 里程碑"会话持久化、错误恢复"**

```
目标: 标注——运行时恢复为 M1 基础能力（Runtime-State 5.4），
      完整恢复体验在此里程碑完善（UserWorkflow 9.3）
类型: 标注对齐 | 涉及: 方案书 9.x | 状态: ✅ 已同步（M4 里程碑）
```

### 结构定义 / 决策落档

**C-006 step.audio 指针与音频派生资产的关系**

```
现状: 方案书 script 示例 audio:{status,path}（内容字段）；
      Runtime 2.1 定义 audio_<step_id> 派生资产——关系未定义
目标: step.audio = 内容指针（artifact_id，不带版本——版本是生命周期信息，
      归 audio 资产外壳的 generated_from：{script, version}）；
      音频文件 audio_n_001_v3.wav 由命名 + 外壳决定；
      内容指针不带版本，避免 Rule-1 违例与版本双源
类型: 结构定义 | 涉及: 方案书第七章示例 / Runtime-State 2.1 | 状态: ✅ 已同步（方案书 7.393/402 + Runtime 2.1）
```

**C-007 Workflow 7.1 QualityIssue 字段与 Runtime 5.5 对齐**

```
现状: Workflow 7.1 列 status/resolution（实体生命周期）；
      Runtime 5.5 裁定为 QualitySnapshot 记录项（无状态转移）
目标: Workflow 7.1 同步为 type/location/rule/severity，
      resolution 由快照间差异派生
类型: 同步修正 | 涉及: Workflow 7.1 / Runtime-State 5.5 | 状态: ✅ 已同步（Workflow 7.1）
```

**C-008 界面技术决策落档**

```
现状: 界面技术已冻结（FastAPI + SSE + React + Vite + TS，UI 评审 2026-08-03），
      方案书第十二章 item 2 仍为"原生前端（推荐）vs 其他"
目标: item 2 标记已确认；React 栈属技术实现约束，不进方案书正文，
      由 UI-Interaction 文档承载 Implementation Baseline
类型: 决策落档 | 涉及: 方案书第十二章 / UI-Interaction（待写） | 状态: ✅ 已同步（方案书第十二章；UI 承载待 UI 文档）
```

**C-016 Workspace 生命周期边界**

```
现状: Runtime 定义 Artifact 不可变，但项目（workspace）删除/归档策略未定义——
      "为什么 Artifact immutable 但项目可以删？"
目标: 加边界声明——Workspace 生命周期（删除/归档）不属于
      Runtime-State v2.3，策略由工程底座（M8）定义；Artifact 不可变
      不延伸至 workspace 级
类型: 边界声明 | 涉及: Runtime-State 0.2/6.x | 状态: ✅ 已同步（Runtime 0.2 边界表）
```

**C-017 Event Taxonomy Clarification（事件词表边界）**

```
现状: 方案书 4.3 六类消息（TextMessage/ToolExecution/CandidateSelection/
      ArtifactChanged/ApprovalRequest/ErrorEvent）为愿景层消息模型；
      UI-Interaction v2.3 6.6 使用 Runtime 实体派生事件投影
      （GenerationStarted/ProposalCreated/MaterialRequested/
      ValidationCompleted/VersionCreated/SessionResumed/ErrorOccurred）——
      两个命名空间重叠，易被误认为两个事件协议
目标: 方案书 4.3 标注"六类消息为交互愿景分类，不作为 Runtime Event
      Contract；具体事件投影由 Runtime-State + UI-Interaction 定义"
类型: 词表边界 | 涉及: 方案书 4.3 / UI-Interaction 6.6 / Runtime-State | 状态: ✅ 已同步（方案书 4.3 标注）
```

**C-018 Candidate ≠ Proposal（生成态 vs 决策态）**

```
现状: A-007 后 RevisionCandidate 与 Proposal 语义易混——"候选"既是
      生成值又是决策请求
目标: 边界冻结——Candidate = 生成态（临时，会话内）；Proposal = 决策态
      （可审计，pending_proposals）；Applied Revision = 资产版本（永久）。
      规则：LLM output → Candidate →（user-visible）→ Proposal →
      （approval）→ Artifact Version；禁止 LLM output → Artifact。
      影响未来 Scene / Voice / Visual Revision
类型: 边界声明 | 涉及: Runtime-State 5.1 / UI-Interaction 5.1 | 状态: ✅ 已登记（M1-Freeze-Audit B 节）
```

**C-019 Revision Context v1 冻结（候选生成输入边界）**

```
现状: A-007 Step Context 注入 narration / purpose / visual_hint / facts / terms
目标: 冻结输入边界——required: current narration / step purpose / visual intent /
      referenced facts（≤5 条）；optional: adjacent step summary（M1 未启用）；
      excluded: entire script / user history / previous rejected candidates /
      hidden reasoning。未来多轮 Agent 不得向此列表追加上下文
类型: 边界冻结 | 涉及: Runtime-State 5.1（candidate）/ services/revision.py |
      状态: ✅ 已登记（M1-Freeze-Audit C 节）
```

**C-020 Quality Vocabulary v1（约束检查 ≠ 事实验证）**

```
现状: Revision Validator 的 source_constraint=checked 与 fact_check 语义
      可能混用（checked 易被误读为"已验证"）
目标: 三词统一——constraint_check（规则约束检查，确定性/半确定）/
      fact_verification（语义事实验证，独立能力，M1 不虚假自动化）/
      human_approval（人工确认，最终裁决）。
      Revision Validator 属于 constraint_check；禁止演化成 fact_check=true
类型: 词表统一 | 涉及: Runtime-State 5.5 / UI-Interaction 6.4 | 状态: ✅ 已登记（M1-Freeze-Audit D 节）
```

**C-021 Proposal Session Ownership Boundary（归属边界，非持久化）**

```
现状: Proposal 被定义为 Runtime Entity；M1 Revision Flow 使用进程内
      pending 保存；Creation Flow 尚未经过 Proposal 生命周期
目标: 冻结 Proposal 所属边界——
      1. Proposal 不属于 Artifact Storage
      2. Proposal 生命周期由 Session Runtime 管理
      3. pending_proposals 作为 Session Snapshot 恢复字段
      4. M1 不建立独立 Proposal Store（避免双源）
      5. M2+ 如需要学习/审计，再定义 Proposal Archive
      命名核心是"Proposal 属于谁管理"，不是"必须持久化"
类型: 边界澄清 | 涉及: Runtime-State 5.1 / 5.4 / UI-Interaction 5.2 |
      状态: ✅ 已登记（Proposal-Flow-Audit，P3）
```

**C-022 Proposal Payload Naming（candidate → payload 统一）**

```
现状: A-007 冻结 Revision Proposal 携带 candidate{old_value, new_value}；
      C-018 已冻结 Candidate ≠ Proposal（生成态 vs 决策态）
目标: Proposal 内部审批载体统一命名 payload（不叫 candidate）——
      防 proposal.candidate.status 式污染（候选对象被当作有生命周期的
      实体挂在提案上）。Creation payload = 大纲内容；Revision payload =
      {old_value, new_value}；validation 保持同级字段（约束检查结果，
      非审批内容）。影响未来 Scene/Voice/Visual Proposal
类型: 命名统一 | 涉及: Runtime-State 5.1 / UI-Interaction 5.1+6.4 |
      状态: ✅ 已登记（Proposal-Flow-Audit，P3）
```

**C-023 Storyboard as Creation Primitive / Media Timeline as Runtime Projection（概念归位）**

```
现状: "Timeline" 一词被用于描述创作层概念（Timeline IR/Segment/Editor），
      与渲染层时间组合混淆；实际创作对象是叙事单元（Step + Scene）
目标: 冻结——
      1. Creator Workspace 以 Storyboard Unit 为创作原语：
         现有 ScriptStep（语义内容）+ Scene IR（视觉意图）+ 创作元数据
         （Proposal 状态 / 素材依赖）的投影视图
      2. Storyboard Unit 不是新 Artifact，不引入独立存储权威
         （维持单一事实源：Script/Scene 仍是权威资产）
      3. Media Timeline 是渲染/运行时下游投影（start/end/轨道/同步）；
         从 Storyboard 编译，非 Storyboard 复制品（TTS 实际时长可
         影响 Timeline 生成）
      4. 音频时长反馈（TTS actual_duration）不引入 Timeline IR 进
         Creator Workspace（音频 ≠ Timeline）
      5. M1 明确排除：Timeline Editor / Track Model / Start-End 坐标 /
         Clip Arrangement——属渲染层概念
类型: 架构术语澄清 | 涉及: 方案书 4.3 / Runtime-State / UI-Interaction |
      状态: ✅ 已登记（M1-Release-Candidate-Report Architecture Positioning）
```

**C-024 Storyboard Unit Boundary（最小创作决策单元）**

```
现状: Storyboard Unit 定义为 ScriptStep + Scene IR 的投影视图（C-023），
      但"最小创作决策单元"的边界未显式冻结——未来 Voice/Scene/Visual
      Proposal 可能各自成体系
目标: 冻结——Storyboard Unit is the smallest creator decision unit。
      用户修改 narration / visual intent / duration expectation 都是
      修改 Storyboard Unit；未来 Voice Proposal / Visual Proposal 均
      挂在 Storyboard Unit 之下（不产生 Voice Unit / Scene Unit /
      Script Unit 三个平行体系）
类型: 边界冻结 | 涉及: Runtime-State 5.1 / UI-Interaction | 状态: ✅ 已登记（M1 Freeze） |
```

**C-025 Runtime Projection Ownership（UI 只发 Intent，不直接编辑）**

```
现状: M1 投影原则（/api/state 只读派生 + 写只经工具）已实现，但
      "UI 与 Storyboard 的关系"未显式冻结
目标: 冻结——
      UI never edits Storyboard directly.
      UI emits: User Intent
      Workflow produces: Proposal / Action
      Runtime applies: Artifact mutation
      即 M1 最重要的设计原则正式化：创作决策链路经 Intent → Proposal/
      Action → Runtime 应用，UI 不持有状态修改能力
类型: 边界冻结 | 涉及: UI-Interaction 第 8 章 / Runtime-State | 状态: ✅ 已登记（M1 Freeze） |
```

**C-026 Audio Projection Boundary（媒体观察投影 ≠ 时间组合原语）**

```
现状: M2 Audio Runtime 引入 AudioSegment（audio 派生资产投影视图），
      未来 M3/M4 易重新引入"AudioSegment 有 duration → 应该成为
      Timeline 输入"的误解
目标: 冻结——
      AudioSegment is a media observation projection,
      not a temporal composition primitive.
      Audio actual_duration may inform downstream compilation,
      but does not own ordering, placement, or synchronization.
      Temporal composition belongs exclusively to Media Timeline.
      （音频实际时长可作 Compiler 输入，不负责排列/定位/同步）
      依赖链：script → {scene, audio} → subtitle（audio/scene 并行，
      subtitle 的 generated_from = audio，非 script——字幕真实边界来自 TTS）
类型: 边界冻结 | 涉及: M2-Audio-Runtime-Boundary / Runtime-State 2.1 |
      状态: ✅ 已登记（M2 Architecture Review） |
```

## 三、销账规则

- 每项落回对应文档后，状态改为"已同步"并注明落回位置
- 本表与 Workflow 文档第 1 章修订登记表内容一致（Workflow 第 1 章为修订的完整格式，本表为索引）
