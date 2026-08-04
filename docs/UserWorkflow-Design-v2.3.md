# CodeNarrator v2.3 — 用户工作流设计规范（UserWorkflow-Design v2.3）

> 版本：v2.3.1 | 日期：2026-08-03 | 状态：正式冻结（候选冻结经 6 项修订后定稿）
> 配套：docs/开发方案书_v2.md（产品愿景）→ 本文档（用户行为规范）→ docs/Runtime-State-v2.3.md（系统状态契约）→ docs/UI-Interaction-v2.3.md（交互映射）

---

## 0. 文档定位与依赖关系

### 0.1 分层位置

本文档是 CodeNarrator v2.3 规格体系第二层：

```
开发方案书 v2.3（产品愿景：定位 / 原则 / 模块 / 质量标准）
        │
        ▼
UserWorkflow-Design v2.3（本文档：用户行为规范——"发生什么"）
        │
        ├───────────────┐
        ▼               ▼
Runtime-State v2.3   UI-Interaction v2.3
（系统状态契约：       （交互映射：如何展示）
 "系统如何记录"）
```

依赖方向单向。禁止反向：UI 需求不得反向修改 Workflow，Workflow 不得反向修改方案书；任何冻结规则变更一律走第 1 章修订登记表。

### 0.2 文档边界（写作约束）

- 本文档只定义**用户行为与系统行为**（"发生什么"），不定义 UI 形态（"如何展示"）
- 不出现 UI 名称：禁止"用户点击右侧活动流里的按钮"；正确写法"系统产生候选，用户选择候选方案"
- 状态 / 枚举 / 数据结构的具体定义归 Runtime-State 文档；本文档引用概念，不重复定义
- 每节带落地标记（M 标记），防止"文档写了就必须做"

### 0.3 M 标记规则

里程碑轴采用**方案书模块编号**（M1 素材收集 / M2 大纲 / M3 脚本 / M4 视觉系统 / M5 成片 / M6 质量评估 / M7 工作台 / M8 工程底座）。"M1 链路里程碑"（素材→大纲→脚本→场景→预览）跨越模块 M1-M4 的最小链路，涉及具体章节时单列。

每节落地标记格式：

```
状态：M1 落地 | 范围：… | 延后：…
```

### 0.4 术语表

| 术语 | 定义 |
|------|------|
| Artifact / 资产 | 素材/知识/大纲/脚本/场景/预览/产物，版本化对象 |
| Step / 步 | 最小创作单元（脚本行），编辑/反馈/失效/确认的原子 |
| Chapter / 章节 | 叙事容器，无独立状态、不参与渲染/反馈/失效 |
| Document / 整稿 | 脚本整体 |
| Revision Scope / 修改范围 | 一次修改请求的作用范围（step / chapter / document） |
| Asset / 资产 | 素材池中的条目（截图/示意，未来含字体/音频等）；视觉素材 = Visual Asset |
| Material Pool / 素材池 | 持续增长的素材资产集合（版本化） |
| AssetRequirement / 资产需求 | 素材池上的派生状态：某资产被场景需要但未到位 |
| MaterialRequest / 素材请求 | 资产需求向用户呈现的动作卡片 |
| Candidate / 候选 | 系统提出的待用户选择/确认的方案 |
| Approval / 确认 | 用户对提案的接受 / 拒绝 / 附修改要求（方案书旧称"审批"，本文档统一用确认） |
| Execution State / 执行状态 | 任务级 idle/running/waiting + 系统级 normal/error，会话承载，不写资产（Runtime-State 4.2） |
| stale | 派生标记：下游资产因上游变更而失效 |
| Change Preview / 变更预览 | 修改确认前展示的受影响资产清单 |

---

## 1. 与方案书的修订登记表

> 规则：方案书已冻结规则不得直接修改；一切变更先登记本表，形成共识后统一落回方案书对应章节。登记表是唯一变更通道。

### A-001 Asset Reference（素材引用校验）

```
Title: Asset Reference Validation
Original: 引用不存在的素材 = schema 校验错误（Agent 重试）
Changed: reference 指向素材池条目；条目允许 pending 状态（资产未到位）；
         场景可带占位符生成与渲染，素材后补
Reason: 素材是迭代获取的，不是一次性的；场景阶段会追加新素材需求
Affected: 方案书第七章 / Workflow（本文档第 5 章）/ Runtime-State / UI
```

### A-002 Schematic Confirmation（示意确认分级）

```
Title: Schematic Confirmation
Original: 人负责"提交运行截图、确认示意"（4.1 协作分工）
Changed: 确认按资产类型分级——human 资产必须逐项确认；
         AI 示意默认可用、可替换、免逐项确认；最终画面仍由用户确认
Reason: 示意可替换，逐张确认是负担；确认点转移为素材请求卡上的"使用示意图"
Affected: 方案书 4.1 / Workflow（第 5 章）/ UI
```

### A-003 Duration Revision Scope（时长修改范围）

```
Title: Duration Revision Scope
Original: 压缩 = 意图级反馈（Freeze-5：M1 不做意图级）
Changed: step 级压缩/缩短 = narration 改写（字段级，M1 可做）；
         全局时长压缩（跨章删除内容、重构节奏）M2+
Reason: 时长压缩是视频产品的必然需求；step 级可字段级处理，不需要意图级分析
Affected: 方案书 M8 Feedback Impact / Workflow（第 4 章）/ UI
```

### A-004 Artifact State Clarification（状态模型澄清）

```
Title: Artifact State Clarification
Original: 仅 draft|approved 两个权威状态；stale 为派生标记
Changed: 不新增权威状态；rewrite_requested 等均为派生标记；
         NeedConfirmation / Generating / Error 不进入资产状态
         （分属派生标记 / Agent 任务状态 / 系统状态）
Reason: 防止状态模型膨胀；UI 展示层状态 ≠ 资产权威状态
Affected: 方案书第七章 / Runtime-State / UI
```

### A-005 Asset Generalization（素材泛化）

```
Title: Asset Generalization
Original: 素材 = 视觉素材清单（material.json，阶段产物）
Changed: 素材泛化为 Asset：素材池为持续增长资产（版本化）；
         条目状态 requested → provided → verified；
         AssetRequirement 为派生视图（声明需要 + scene reference 缺失），
         不修改 Scene IR schema；
         Scene Asset Reference Rule：Scene IR 只声明依赖，
         Material Pool 管理生命周期，AssetRequirement 表达满足情况——
         Scene IR 禁止持有资产生命周期状态
Reason: 未来需要字体/音频/TTS 等非视觉依赖；保持 Scene IR 冻结；
        防止 scene 污染为 asset_status 之类的混合对象
Affected: 方案书 M1 素材收集 / 第七章 / Workflow（第 5 章）/ Runtime-State
```

### A-006 Dependency Graph Clarification（依赖图表述澄清）

```
Title: Dependency Graph Clarification
Original: 依赖是固定树（material→outline→script→scene→{audio,subtitle}→render），
         不需要通用图（方案书第七章）
Changed: 固定类型依赖图：类型间关系固定，实例间多对多（一个资产可被
         多个下游引用）；声明式依赖边（generated_from / reference）；
         不实现任意 DAG 编辑与图搜索影响分析，只实现已知资产类型间的
         固定传播规则
Reason: 素材可被多场景引用、知识可影响多步——严格说不是树；
        表述不准确会导致 Runtime-State 被迫补通用图能力
Affected: 方案书第七章 / Workflow（第 6 章）/ Runtime-State
```

### A-007 Revision Candidate Generator（修订候选生成器）

```
Title: Revision Candidate Generator
Original: 修订输入 = 用户意图文本（5.1"输入是修订请求，不是编辑框"），
          但实现中意图文本被直接作为 narration 值写入（GUI 绕过，违反规格）
Changed: 补运行链：Revision Intent → Candidate Generation（LLM 只产
         候选，不落盘）→ Proposal（candidate/validation 随提案承载）→
         Change Preview（old/new 对照 + 约束检查结果）→ 用户确认 → 应用。
         LLM 只做 Candidate Producer；人做创作决策；Runtime 管状态版本。
         Validation 语义分级：entity/numeric/length 确定性校验（pass）；
         style 半确定（warn）；source_constraint=checked（prompt 级约束
         + 人审兜底——不虚假自动化 NO_INVENTED_CONTENT）。
         候选不携带模型内部评价（无 confidence / ai_reason）。
Reason: 意图文本直接作为值写入违反"输入是修订请求"规格；Workflow 4.1
        已定义 P2/P3 触发"产候选"，Runtime 缺承载结构；候选生成器边界
        防止滑向不可控的"AI 编辑器"
Affected: Runtime-State 5.1（Proposal Entity）/ UI-Interaction 5.1 + 6.4 /
          方案书（无正文变更，经 ChangeLog 落回）
```

---

## 2. 用户目标模型

状态：M1 落地（全部原则 M1 生效）

### 2.1 Step-first（步优先）

- Step 是唯一可编辑原子：编辑、反馈、失效传播、候选、确认、时间线全部以步为对象
- Chapter 是叙事容器：无独立状态、不参与渲染/反馈/失效；章节元数据（标题/目的）变更是容器级编辑，不触发步级失效；秒数预算是派生参考，变更只影响时长质量标准对照，不直接失效步
- 改一步只影响一步的下游；步级操作是 M1 交互的最小入口

### 2.2 Artifact as Collaboration Object（资产即协作对象）

- 用户与系统通过资产协作，不通过对话
- 一切资产可见、状态可见（draft/approved + 派生标记）
- 用户零工程操作：文件、路径、JSON 不面向用户
- 系统不创造产品中不存在的状态（A-004）

### 2.3 Feedback Entry Model（反馈入口模型）

- 反馈可从任意资产入口进入：Feedback → Impact Analysis → Candidate/Change → Approval → New Version
- M1 只暴露 step 级反馈入口；chapter/scene 级入口 M2+（机制通用，入口逐步开放）
- 反馈表达 = 修改请求（携带修改范围与约束），不是自由对话

---

## 3. M1 主工作流

状态：M1 链路落地 | 延后：大纲编辑器与章节级操作 M2（见 3.3）

### 3.1 Material Import（素材导入）

1. 用户发起新建项目，指定素材来源（GitHub URL / Markdown / 文本）与目标时长
2. 系统收集素材 → 素材池（原始内容不进 LLM 上下文）+ 知识（事实表带源引用、术语表）
3. 系统展示素材包摘要与资产需求清单（详见第 5 章）
4. 用户补充 human 资产（截图/文件）或接受 AI 示意（A-002）

### 3.2 Knowledge Extraction（知识提取）

1. 系统提取事实/术语/概念关系，每条带源引用
2. 用户可查看知识摘要；知识随素材池追加而增量更新（素材池新版本 → 知识失效 → 按需再生成）

### 3.3 Outline Candidate（大纲候选）

状态：M1 链路落地 | 范围：选版式、生成候选、用户选择、形成大纲资产 | 延后：附修改要求重写、大纲编辑器、章节级操作（M2 完整）

1. 用户选择大纲版式（由浅入深 / 按场景 / 按痛点——预制版式卡，无默认必须选）
2. 系统按所选版式提案 1 版大纲 + 每章秒数预算（含开场钩子 / 反直觉点 / 章节事实依据；版式可换：原候选丢弃，重新生成）
3. 用户确认后大纲定稿（draft → approved）；定稿内容（钩子/反直觉点/章节目的/时长/事实依据）持续可查看
4. 延后（M2）：附修改要求重写（"选 B，第 4 章放入 X" → 系统重写 → 再次候选/确认）

### 3.4 Script Step Generation（脚本步生成）

1. 系统先为每章生成**步计划**（A-009：每步 key_message / intent / duration_sec / visual_hint / fact_refs——步数由内容决定，非固定模板；计划失败降级模板）
2. 初稿按步生成（每步：narration / purpose{intent, key_message} / visual_hint / duration_sec / fact_refs；逐步生成时注入前步口播保持连贯）
3. 生成过程步进呈现（步生成即可见，非一次性全文）
4. 每步落为 draft 资产；步内场景（Scene IR）按 3.6 生成

### 3.5 Step Review（步审阅）

1. 用户逐步审阅（文案/目的/画面提示/时长）
2. 用户确认步：draft → approved（确认 = 用户对当前版本的承诺）
3. 用户可发起步级修改 → 进入第 4 章修订工作流

### 3.6 Scene 生成与预览

1. 系统按 Scene Planning 链路为每步生成 Scene IR（intent → Matrix → Generator，方案书第七章）
2. 场景引用资产缺失时：生成不阻塞，占位符渲染（A-001）
3. 用户可预览任意步的画面；场景直接修改入口 M1 不开放（selection_origin=user 是低频覆盖，M4 场景设计器承载）
4. 上游步被修改 → 场景 stale → 再生成（第 6 章）

---

## 4. Revision Workflow（修订工作流）

状态：step 级 M1 落地 | 范围：narration / visual_hint / duration 字段级 | 延后：chapter / document 级 M3+

### 4.1 Trigger Source（触发来源）

| 优先级 | 来源 | 性质 | 行为 |
|--------|------|------|------|
| P1 | 用户反馈 | 主动修改 | 直接进入修改流程（仍受 4.4 确认保护约束） |
| P2 | 质量检查失败（第 7 章） | 客观失败候选 | 产候选，需用户确认 |
| P3 | 系统建议 | 主观优化建议 | 产候选，可聚合延后展示，需用户确认 |

- 优先级是**调度优先级**，不是修改权限：所有最终修改（含 P1）以用户确认为准
- P2/P3 一律只产候选，不直接修改（人只做创作判断，4.1 铁律）
- P3 建议可聚合展示，不打断当前操作

### 4.2 Revision Scope（修改范围）

| 范围 | M 标记 | 允许的操作 |
|------|--------|-----------|
| step | M1 | narration 改写（含"缩短"等约束型改写）、visual_hint 更新、duration 调整 |
| chapter | M3+ | 章内整体重写（保章内语气统一） |
| document | M3+ | 全文重写（保整体语气统一、重组结构） |

- 修改请求必须携带范围；系统按范围做影响分析
- 默认只修改 draft 资产；涉及 approved 资产走 4.4 确认流程
- 任何范围的修改都产生新版本（第 9 章）

### 4.3 Impact Analysis（影响分析）

- 字段级映射（M1，确定性规则）：
  - narration 变更 → 该步 scene / audio / subtitle 失效
  - visual_hint 变更 → 该步 scene 失效
  - duration 变更 → 该步时长 + 时间线重排
- 意图级兜底（M3+）：字段未变但意图变化（"压缩全文"）→ 影响扩展到相邻步/章/整稿
- **Change Preview（变更预览）**：修改确认前，系统展示受影响资产清单（影响范围）；确认后按 stale 顺序再生成

### 4.4 Approval（修改确认）

approved 资产被修改范围波及时：

```
Rewrite Request（携带范围 + 受影响资产清单）
        ↓
用户确认（或拒绝）
        ↓
确认 → 受影响资产 → draft → 再生成
        ↓
用户重新确认（draft → approved）
```

- approved = 用户承诺过的版本；修改需要"提高权限"（确认），不是不可改
- 拒绝：不产生变更，可附理由/新要求
- 待确认期间，受影响资产保持 approved + 派生标记"待确认重写"（A-004）

---

## 5. Material Pool & AssetRequirement（素材池与资产需求）

状态：M1 落地 | 范围：截图/文件类素材 + AI 示意 | 延后：字体/音频/TTS 等非视觉依赖 M2+

### 5.1 Material Lifecycle（素材生命周期）

- 素材池是**持续增长资产**：素材收集后仍可追加（写脚本/场景阶段发现缺素材 → 补素材）
- 每次追加产生新版本（版本化）
- 条目状态：requested（需要但未到位）→ provided（文件到位）→ verified（Release Gate 的画面-素材映射验证通过，见第 7 章）

### 5.2 Requirement Generation（需求产生）

- 两个来源：① 素材收集阶段的声明需要（素材清单：系统按画面需求列出，带描述）② 派生需要（scene reference 指向未 provided 的资产）
- AssetRequirement 是**素材池上的派生视图**，不是 Scene IR 字段（Scene IR schema 冻结不动，A-005）
- **Scene Asset Reference Rule（场景资产引用规则）**：
  - Scene IR 负责**声明依赖**（需要什么资产）
  - Material Pool 负责**管理资源生命周期**
  - AssetRequirement 负责**表达依赖满足情况**
  - 禁止：Scene IR 持有资产生命周期状态（如 `asset_status: missing`）
- 需求描述（如"Claude Code 设置页面截图"）存于素材池条目元数据

### 5.3 MaterialRequest（素材请求）

- 需求活跃（requested）时，系统产生素材请求卡，提供三个动作：
  - 上传 human 资产（用户提供文件）——必须确认
  - 使用 AI 示意（系统生成示意）——默认可用、可替换、免逐项确认（A-002）
  - 跳过（继续）——场景占位符渲染，请求保持 open 可后补
- 素材到位 → provided；验证通过 → verified（第 7 章 Release Gate）
- 素材请求是"资产依赖缺失事件"，不是用户请求；未来字体/音频/外部链接同样走此机制

---

## 6. Impact Analysis（影响分析与失效传播）

状态：M1 落地（字段级规则）| 延后：通用影响推理 M3+（意图级兜底）

### 6.1 Dependency Graph（依赖图）

- 依赖是**固定类型依赖图**（material → knowledge → outline → script → scene → {audio, subtitle} → render）：类型间关系固定，但实例间存在多对多（一个资产可被多个下游引用）
- 用**声明式依赖边**记录（generated_from / reference），命名约定即依赖声明
- M1 实现：已知资产类型之间的固定传播规则
- M1 不实现：任意 DAG 编辑、图搜索影响分析（A-006）

### 6.2 Stale Propagation（失效传播）

- 上游变更 → 下游自动标记 stale（派生标记，不可人工设置）
- Regeneration Planner：按 stale 顺序只再生成受影响资产（改一步文案 = 只再生成该步 scene/audio/subtitle，不重跑全流程）
- stale 覆盖：人工修改、反馈改写、restore、范围改写全部统一走此机制

### 6.3 Change Preview（变更预览）

- 修改确认前：系统展示受影响资产清单与再生成范围
- 修改确认后：stale 标记更新，受影响预览标记失效，按需再生成

---

## 7. Quality Gate（质量门）

状态：检查引擎定义 M1 落地（M1 不运行）| Revision Check M3+ | Release Gate M6

### 7.1 Check Engine（检查引擎）

- 一套检查实现，两套策略（建议 / 阻塞），不建两套引擎
- 共享检查项：Fact Check（断言-事实映射）/ Reference Validation（引用/素材引用完整性）/ Narration Density（每 10 秒一个信息点）/ Duration Budget（步时长与预算误差）/ Visual Mapping（画面-素材映射）
- 检查结果 = **QualitySnapshot 中的记录项**（type / location / rule / severity），定位到步；**不维护实体生命周期**——resolution 由快照间差异派生（Runtime-State 5.5）

### 7.2 Revision Check（修订检查）

- 时间：M3+（改写循环内）
- 性质：建议（帮助修改）
- 输入：draft 资产 | 输出：候选修订（未过项作为下一轮改写输入）

### 7.3 Release Gate（发布门）

- 时间：M6（出片前）
- 性质：阻塞（阻止输出）
- 输入：release candidate（最终脚本 + 画面）| 输出：pass / block（block 携带问题清单）
- 通过 → 允许进入渲染（M5）；未通过 → 问题清单 → 修订工作流

---

## 8. Approval Model（确认模型）

状态：M1 落地（步级 + 素材请求 + 高风险操作两段式）| 延后：章节/整稿级确认 M2+

### 8.1 Proposal（提案）

- 所有系统提出的变更统一为提案：大纲候选、步修改、素材请求、场景修改、高风险操作（出片/锁定素材等）
- 提案分两类：
  - **Creation Proposal（创建提案）**：不存在旧版本，目标是建立资产——初稿生成、大纲候选、素材请求；确认 = 选择/采纳
  - **Revision Proposal（修订提案）**：存在旧版本，目标是修改资产——步修改、场景修改；确认 = 4.4 流程
- 提案携带：目标资产、变更摘要、影响范围（Change Preview）

### 8.2 Confirmation（确认）

- 用户对提案：接受 / 拒绝 / 附修改要求
- 确认是创作决策，人只做创作判断（4.1 铁律）
- 确认分级（按资产类型与风险）：human 资产必须确认；AI 示意默认可用（A-002）；步修改需确认；高风险操作两段式（propose → apply 分离）

### 8.3 Apply（应用）

- 确认 → 应用 → 产生新版本（不可变，第 9 章）
- 拒绝 → 提案作废，可注入反馈/新要求
- 应用结果统一以资产版本变化呈现

---

## 9. Version & Session Recovery（版本与会话恢复）

状态：版本机制 M1 落地（Artifact Runtime）| Restore 工作流已定义、UI 延后 | 会话恢复见 9.3

### 9.1 Immutable Version（不可变版本）

- 资产不可变：任何变更产生新版本（v1, v2, ...），当前指针指向最新版
- 历史版本保留（可审计、可回溯）；不做原地修改

### 9.2 Restore（回退）

- Restore 是创作决策：只有用户能发起（系统不能自我回退）
- 恢复 v10 = 创建新版本 v13（内容 = v10 副本），不是实际回滚（Git 式不可变）
- 恢复后下游 stale 正常传播（script 恢复 → 场景全部 stale → 按需再生成）
- M1 只定义工作流，不实现 UI

### 9.3 Session Resume（会话恢复）

状态：运行时恢复 M1 落地 | 延后：用户可感知的恢复体验 M2+

```
SessionInterrupted（中断：关闭 / 网络 / 崩溃）
        ↓
SessionResume（恢复）
        ↓
Restore Runtime Context（恢复运行上下文）
        ↓
Continue Pending Task（继续未完成任务）
```

- 拆分两级：
  - **运行时恢复（M1 必须）**：checkpoint 续跑，未完成任务状态恢复——工程底座能力，用户无感知
  - **恢复体验（M2+）**：用户可感知的恢复（如"上次到 Scene12，继续"）——产品能力
- 用户重进项目：资产状态不变（资产状态与会话分离）
- 会话具体状态定义归 Runtime-State 文档

---

## Appendix：能力与里程碑映射

| 能力 | 里程碑 | 说明 |
|------|--------|------|
| 素材导入 / 素材池 / 资产需求 / 素材请求 | M1 | 素材收集模块；A-001 / A-002 / A-005 |
| 知识提取（事实表 + 源引用） | M1 | 素材收集模块 |
| 大纲候选（3 版 + 时长预算） | M1 链路里程碑 → M2 完整 | 大纲设计模块；M1 只做候选-选择闭环 |
| 脚本步生成 / 步审阅 / 步级确认 | M1 链路里程碑 → M3 完整 | 脚本写作模块 |
| 步级字段修订（narration / visual_hint / duration） | M1 | A-003 |
| Scene IR 基础生成 + 占位符渲染 | M1 链路里程碑 | 视觉系统模块基础 |
| 场景修改入口（selection_origin=user） | M4 | 场景设计器 |
| chapter / document 级重写 | M3 | 全文重写保语气统一 |
| Revision Check | M3 | 改写循环内建议检查 |
| Release Gate | M6 | 出片前阻塞检查 |
| Timeline / 音频 | M2 | — |
| 渲染导出 | M5 | — |
| 版本化写入 / stale 传播 / Regeneration Planner | M1 | 工程底座 M8 基础 |
| Restore UI | M2+ | 工作流已定义（9.2） |
| 会话恢复（运行时） | M1 | 工程底座 M8 |
| 会话恢复体验（用户可感知） | M2+ | — |
| 高风险操作两段式 | M1（机制演示） | propose / apply |
