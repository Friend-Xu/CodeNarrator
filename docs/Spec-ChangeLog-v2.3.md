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

**C-027 Proposal Boundary Rule（AI 输出进入 Proposal 层的门槛——M3 冻结原则）**

```
现状: 生成点机制不一致——outline/narration 修订走 Proposal；
      scene/visual/voice 直写资产（AI=Director，Human=Viewer）
目标: 冻结 Proposal Boundary Rule v1——
      An AI output must enter the Proposal layer iff:
      A) it changes Storyboard creative semantics
         (content choice / expression / visual direction /
          voice identity / structure organization)
      AND B) Human can reasonably hold a preference
         before materialization (A/B options exist).
      Excluded: format conversion, encoding, timing computation,
      subtitle segmentation, file generation, render execution.
      （格式转换/编码/时间计算/字幕切割/文件生成/渲染执行不进入 Proposal）
      Visual 拆两层：Visual Direction Proposal（创作决策，需 Proposal）
      vs Visual Artifact Generation（生产，不需 Proposal）
类型: 边界冻结（M3 Review-01） | 涉及: 方案书 / Runtime-State（M3 落回）
      | 状态: ✅ 已登记（C-027 Candidate → 用户裁决冻结，M3 落回待 Review-02 粒度定稿）
```

**C-028 Narration Initial Generation Boundary（初稿是否走 Proposal——已关闭）**

```
现状: Outline Proposal → write_script() 直写 Script Artifact——
      用户确认了"讲什么"（outline）但未确认"怎么讲"（narration：
      叙事顺序/强调点/示例选择/技术深度/解释方式，均属创作语义）
目标: ✅ Closed（M3 Review-02 裁决）——
      冻结句: Initial generation may bypass Proposal when a validated
      correction path exists.
      （初稿生成可绕过 Proposal，当且仅当存在已验证的修订路径）
      依据三因素判别：Creative Ownership 高 / Irreversibility 中 /
      Correction Cost 低（A-007 修订流已存在）→ system_default + 后置确认
类型: 待决登记（M3 Review-01） | 涉及: Runtime-State / UI-Interaction
      | 状态: ✅ Closed（M3 Review-02，2026-08-03） |
```

**C-029 Decision Visibility Policy v1（Proposal 展示三态——M3 冻结）**

```
现状: Proposal 展示未分级——所有决策同等打断用户；
      100 个 Storyboard Unit 逐个确认 = Proposal 地狱
目标: 冻结三态（避免 "Silent" 措辞——Silent 易被理解为用户不知情）——
      Execution Only:      纯生产行为，无创作决策（subtitle 切割 / TTS
                           渲染 / mp4 编码），不产生决策记录
      System Applied:      系统依据默认规则执行，有记录、可查、可修订
                           （如 voice identity 默认 zh-CN-Xiaoxiao）
      User Review Required: 必须人工确认（Decision Risk 规则触发）
      Trigger Rule 冻结：禁止 AI confidence 触发（C-020 教训——
      confidence 回答"模型多确定"，不是"用户是否应拥有决策权"）。
      Decision Risk Rule（规则非评分）:
      IF Creative Ownership = High AND (Irreversibility = High
      OR Correction Path = Missing) THEN User Review Required
      Review Queue 只是 Projection：Proposal 仍属 Session Runtime
      （C-021），队列是只读投影（同 Quality Projection），不建第二事实源
类型: 边界冻结（M3 Review-02） | 涉及: UI-Interaction / Runtime-State
      | 状态: ✅ 已登记（M3 Review-02.2 定稿中） |
```

**C-030 decision_origin（决策来源记录——M3 冻结）**

```
现状: 决策来源无记录——system_default 应用与 human 确认不可区分，
      无法回答"这个值谁决定的"
目标: 字段名 decision_origin（不用 decision_source，避免与
      generated_from 的"资产来源"语义混淆）：
      Proposal 承载 { decision_origin: "human" | "system_default" | "rule" }
      Artifact 不增加核心字段（防 C-010 污染），仅经
      generated_from.proposal_id 回溯决策记录
      禁止 "AI accepted" 措辞——Human Authority 是唯一决策者，
      system_default 是用户授权的默认规则执行
类型: 边界冻结（M3 Review-02） | 涉及: Runtime-State §5.1 / UI-Interaction
      | 状态: ✅ 已登记（M3 实现时落回） |
```

**C-031 Review-02 Decision Matrix v1.1（M3 Design Baseline）**

```
现状: 生成点机制不一致（outline/narration 修订有 Proposal，
      scene/visual/voice 直写或固定默认），粒度政策缺失
目标: 冻结矩阵（M3 Design Baseline）——
      | Dimension            | Decision Level  | Default           | Override              | Recovery            |
      |----------------------|-----------------|-------------------|-----------------------|---------------------|
      | Outline              | Project         | Human selection   | Structure change      | Proposal            |
      | Narration Initial    | Unit            | System default    | User revision         | A-007               |
      | Narration Revision   | Element         | Human Proposal    | Intent change         | A-007               |
      | Scene                | Unit            | Human Batch Review| Scene change          | Scene Revision（M3） |
      | Visual Direction     | Project + Unit  | System default    | Style deviation       | Visual Proposal     |
      | Visual Generation    | Execution       | System            | N/A                   | Regenerate          |
      | Voice Identity       | Project         | System default    | Brand/persona change  | Voice Proposal      |
      | Voice Expression     | Unit            | System default    | Emotion override      | Voice Override      |
      | Voice Rendering      | Execution       | System            | N/A                   | Regenerate          |
      Scene 冻结表述: Scene is Unit-level decision until Scene
      Revision Capability exists.（不提前承诺异常化——场景影响链
      scene→visual→asset→render→final 长于 narration）
类型: 设计基线（M3 Review-02） | 涉及: Runtime-State / UI-Interaction
      | 状态: ✅ 已登记（M3 Design Baseline） |
```

**C-032 Correction Capability Contract v1（修订路径最低标准——M3 冻结）**

```
现状: "Correction Path Exists" 无定义——Trigger Rule 关键变量会漂移；
      场景无修订路径却难以论证为何必须 Human Review
目标: 冻结——
      A generation point may bypass upfront Human Review only when:
      1. The decision is eligible for System Applied under Decision Matrix;
      2. A Correction Path Exists.
      Correction Path Exists requires:
      R1 Targetable — 可精确定位（artifact + 定位键 + 字段）
      R2 Candidate — 用户意图驱动的候选变更；单候选 + old/new 对照即可，
         不要求多候选（Correction Candidate 是修复已存在决策，非探索方向）
      R3 Two-phase — 遵循 Proposal → Apply 生命周期（C-021）
      R4 Propagation — 依赖失效与重生成计划保持正确（单跳语义）
      R5 Reviewable — 应用前用户能理解变更影响（narration: 文本 diff /
         scene: 结构 diff / voice: 参数 diff——不一定是视觉 preview）
      Missing any requirement keeps the generation point under
      Human Review Required.
      定位: Correction Path Exists 是 System Applied 的必要条件，不是
      充分条件——完整判定三层：
      C-027（什么进入决策体系）→ Decision Matrix（默认谁拥有决策）
      → Correction Contract（何时可降低前置确认）
类型: 边界冻结（M3 Review-02.2） | 涉及: Runtime-State / UI-Interaction
      | 状态: ✅ 已冻结（用户裁决 2026-08-03） |
```

**C-033 Decision Risk Separation（决策风险分离——M3 冻结）**

```
现状: "是否人工介入"与"这次变化多大"易混为一个运行时评分问题——
      三因素若参与运行时计算会变成伪权威（confidence/score/ranking）
目标: 冻结——
      Decision Risk v1 = Static Decision Policy + Dynamic Change Significance
      1. Creative Ownership / Irreversibility / Correction Capability
         属于设计期决策矩阵（决定默认决策所有权），不参与运行时计算
      2. Runtime escalation 唯一依据为 Change Significance
      3. Change Significance 使用确定性结构 diff（输入仅限 artifact fields /
         proposal payload / dependency metadata；禁止 prompt / LLM 解释 /
         confidence / quality score / ranking）
      4. Significance 为离散枚举（high | medium | low），不是连续评分
      5. Decision ownership 不可由 Change Significance 改变
         （diff 大不能创造 Proposal；diff 小不能降级 Human Review——
         默认所有权只由 Decision Matrix 决定）
      6. Correction Capability 是 System Applied 的必要条件，不是自动授权
      升级规则（System Applied 默认下）:
      low → apply + record（decision_origin=system_default）
      medium → apply + reviewable notification（批量浏览）
      high → suspend + User Review Required
      纯函数: classify_change(old, new) -> "high"|"medium"|"low"
类型: 边界冻结（M3 Review-02.2） | 涉及: Runtime-State / UI-Interaction
      | 状态: ✅ 已冻结（用户裁决 2026-08-03） |
```

**C-034 Proposal Review Projection Boundary（Batch Review 投影边界——M3 冻结）**

```
现状: Batch Review / Review Queue / System Applied History 易被误建为
      Runtime Entity（BatchReviewState/Status/Flow → 重新造 Workflow）
目标: 冻结——
      Batch Review is a projection, not a Runtime Entity.
      Proposal remains the only decision container.
      Review Queue:
      - derives from Proposal state（proposed + execution_policy）
      - has no lifecycle / no persistence authority
      Batch operation:
      - executes multiple Proposal applies（N 次 apply()）
      - does not introduce atomic batch transaction
        （100 个 Unit 第 37 失败 → 1-36 accepted / 37 pending / 38+ 可用）
      Proposal 字段模型（C-033 补充）:
      decision_origin: human | system_default | rule
      significance: high | medium | low（描述变化大小，不承担状态机职责）
      execution_policy: auto_apply | require_review（流程状态）
      status: proposed | accepted | rejected
      Runtime Event 分级:
      high + require_review → ReviewRequested
      medium → ReviewSuggested（非阻塞，批量浏览）
      low + auto_apply → 无事件
类型: 边界冻结（M3 Review-02.3） | 涉及: Runtime-State / UI-Interaction
      | 状态: ✅ 已冻结（用户裁决 2026-08-03） |
```

**C-035 Decision Provenance Log（决策溯源日志——M3 冻结）**

```
现状: system_default 应用无历史记录——用户无法回答"为什么 voice
      现在是这个"；artifact version history 只记录"v3 created"，
      不记录"系统默认应用还是用户选择"（违反 C-029: system_default
      applied ≠ AI accepted）
目标: 冻结——
      Accepted system_default decisions must retain provenance.
      存储: session/decision_log.jsonl（append-only，天然适合决策历史）
      条目: {id, proposal?: proposal_id, artifact?, version?,
            origin: human|system_default|rule, action, ts}
            proposal 可选——system_default 初稿类（write_script 等
            无 proposal 的生成）以 artifact+version 定位
      定位:
      - 不参与恢复状态（非 Recovery source）
      - 不作为 Artifact Source
      - 不产生第二事实源
      - 只是 provenance ledger（解释自动决策 + 支持用户收回决策权）
      Artifact Provenance Boundary（补充，Review-02.3）:
      1. Artifact does not store decision_origin, significance,
         or review metadata.（C-010 外壳保持零字段）
      2. generated_from 只承担来源回溯（依赖边 [{artifact, version}] 不变）；
         proposal_id 可选引用——有 Proposal 的决策经其回溯，
         无 Proposal 的生成（system_default 初稿类如 write_script）
         不制造虚 Proposal，来源记录以 artifact+version 定位 decision_log
      3. Decision provenance is resolved through derived query layer
         （决策服务显式查询：decision_service.get_origin(artifact_id, version)；
         不提供 store.read_with_origin()——该 API 暗示 origin 是资产字段）
      4. MCP/UI 需要决策上下文时必须显式查询 provenance service
      5. Provenance lookup failure must not affect artifact validity
      查询模型:
      Artifact Version → generated_from（source record）+ provenance
      lookup → Decision Log → Proposal(optional)
      Provenance Referential Integrity（双向，逻辑约束非 DB FK，测试断言）:
      每条 artifact.generated_from.proposal_id 在 decision_log 恰有一条；
      每条已应用决策记录可定位其产物 artifact version
类型: 边界冻结（M3 Review-02.3） | 涉及: Runtime-State / UI-Interaction
      | 状态: ✅ 已冻结（用户裁决 2026-08-03） |
```

**C-036 Proposal Dependency Direction（Proposal 依赖方向——M3 冻结）**

```
现状: 生成点之间存在隐式执行顺序（scene→visual→voice），易被误认为
      Proposal 级依赖链——Proposal→Proposal 会造成 pending decision
      graph（cascade accept/reject + partial approval = 第二套状态机）
目标: 冻结 DAG 形态——星型为主 + 单链（跟随语义归属，非执行顺序）:
      Confirmed Storyboard Unit
            ├── Scene Proposal ──→ Visual Direction Proposal（依赖
            │                      confirmed scene——视觉是 scene 的
            │                      视觉化）
            └── Voice Proposal（并行——voice 语义来源是 script step
                                narration，不是 scene）
      Proposal Dependency Graph follows semantic ownership,
      not execution order.（执行顺序不是依赖关系）
      Rule 1 — Proposal Input Boundary:
        MAY consume: Confirmed Artifact | Derived Projection |
          System Configuration | Explicit User Intent
        MUST NOT consume: Pending Proposal Payload | Rejected
          Proposal | Hidden Candidate
        User Intent 是 Decision Trigger 不是 Decision Source——
        意图必须经 Candidate → Proposal → Artifact 流程，禁止绕过
        Proposal 直达 Artifact
      Rule 2 — Proposal Independence:
        A Proposal cannot become another Proposal's dependency.
        （Proposal → Proposal 禁止）
      Rule 3 — Candidate Isolation:
        Candidate generation may explore alternatives internally
        （candidate ↔ candidate 生成阶段参考允许）；
        Candidate relationships: transient / non-persistent /
        non-authoritative——禁止候选落持久化依赖
      Rule 4 — Artifact Version Confirmation Boundary:
        Only confirmed Artifact Version creates cross-stage
        dependency. Proposal → Human Decision → Artifact Version
        → next Proposal input（Artifact Version 是唯一跨阶段确认边界）
      Rejected Proposal 拆分:
        A. Rejected 不可作为依赖输入（历史决策结果非创作输入）
        B. Rejected Feedback 可进入重生成: Rejected → User Feedback
           → Candidate Generation → New Proposal（必须经 Candidate，
           禁止旧 payload 直接复制为新 Proposal——防隐式继承）
      Runtime Constraints（实现边界，非 API/类名——阻止错误实现）:
        RC-1 No Proposal Dependency Graph: Proposal dependency is
             represented by confirmed artifact references
             （consumes: [{artifact, version}]），not Proposal-to-
             Proposal edges. Proposal 是 Runtime Entity，Artifact
             Version 才是跨阶段稳定锚点。Proposal dependency is
             acyclic by construction because dependencies terminate
             at Artifact Version, not Proposal nodes.
        RC-2 Dependency Validation: Proposal 创建前必须验证每个
             consumes——artifact exists AND version exists AND
             version is confirmed；否则 Proposal creation rejected
             （reason: unconfirmed_dependency——不是生成失败，
             是 Proposal 不成立）
        RC-3 Stale Propagation: 沿用 M2 单跳语义——锚点版本差 →
             proposal.input_stale=true；禁止级联失效
             （scene changed → 只标依赖它的提案 input_stale，
             不 invalidate voice/outline）
        RC-4 Blocked Proposal Forbidden: 不存在 Proposal.status =
             blocked——等待依赖属于 Generation Scheduler 职责，
             不是 Proposal Lifecycle（blocked 等价偷偷引入
             Workflow Engine）
        RC-5 Candidate Before Confirmation: 允许 transient preview
             （基于候选的临时渲染，不持久化）；禁止 Candidate →
             persist → Proposal（候选不是 Runtime Entity）
        RC-6 冻结句: A future decision cannot exist before its
             decision anchor exists.（未来决策不能先于语义锚点——
             Visual 未确认 Scene 时不创建 Proposal，等锚点 confirmed
             触发生成）
类型: 边界冻结（M3 Review-03） | 涉及: Runtime-State / UI-Interaction
      | 状态: ✅ 已冻结（用户裁决 2026-08-03） |
```

**C-037 Decision Authority Boundary（决策权边界——M3 冻结）**

```
现状: 语义规则已冻结"AI 不能 approve/apply"，但工具层无执行——
      所有 MCP 工具 @mcp.tool() 平权注册，Tool availability ≠
      Authority enforcement（AI 理论可全链 rewrite→propose→apply
      自我完成修订）
目标: 冻结——
      1. Authority Model（权力三分 + 中性两类）:
         Power-bearing: Generation / Execution / Decision
         Non-authoritative: Observation / Analysis
         AI: Observation + Analysis + Generation
         Runtime: Execution（under policy）
         Human: Decision
         四句 invariant（审计检查点）:
         Observation does not mutate.
         Analysis does not decide.
         Generation does not approve.
         Execution does not own intent.
      2. Ownership Rule: Human owns Decision; Runtime executes
         policy; AI generates and analyzes.
      3. AI Boundary（永不拥有）: No approve / No reject creative
         choice（AI rejection ❌，Constraint rejection ✅——规则
         拦截是 Rule Enforcement 不是 AI Decision）/ No define
         intent / No direct artifact mutation.
      4. Runtime Boundary: Validate / Execute approved|system
         policy actions / Rule rejection ≠ AI rejection.
      5. Delegation Boundary: Future extension only——C-030 枚举
         {human, system_default, rule} 不扩展（delegated_policy
         是候选注记，与 system_default 区分：system_default =
         系统设计时用户批准的 policy；delegation = 用户显式转移
         决策范围）。Delegation never grants AI ownership——主体
         仍是 Human delegated Runtime policy。未来实现走 F-series。
      6. Tool Authority Mapping（Implementation Note）:
         Tool availability ≠ Authority enforcement.
         propose/rewrite → Generation（AI/User）
         validate → Analysis/Rule（Runtime）
         apply → Execution（Authorized Runtime；apply ≠ Decision，
           但 unauthorized apply = authority violation）
         approve/select → Decision（Human only）
         实现约束: 工具元数据 authority_required:
         human | runtime | public；MCP gateway 拒绝非法调用方；
         UI 保留现有 human confirmation flow。
      7. Edge Cases: validator rejection（规则非 AI）/ auto_apply
         （system_default applied ≠ AI accepted，AI 未参与
         accept/reject）/ execution-only artifact（subtitle 等：
         无 Proposal 无 Approval）/ future delegation（候选）。
类型: 边界冻结（M3 Review-04） | 涉及: Runtime-State / UI-Interaction
      | 状态: ✅ 已冻结（用户裁决 2026-08-04）；§6 实现落点待
      Implementation Alignment Audit 核验 |
```

## 三、销账规则

- 每项落回对应文档后，状态改为"已同步"并注明落回位置
- 本表与 Workflow 文档第 1 章修订登记表内容一致（Workflow 第 1 章为修订的完整格式，本表为索引）
