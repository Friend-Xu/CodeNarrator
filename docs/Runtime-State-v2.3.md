# CodeNarrator v2.3 — 系统状态契约（Runtime-State-Design v2.3）

> 版本：v2.3.1 | 日期：2026-08-03 | 状态：正式冻结（规格同步轮微调：Execution State 命名 / 主生成链注 / audio 指针 / Workspace 边界，见 docs/Spec-ChangeLog-v2.3.md C-001/C-002/C-006/C-016）
> 配套：docs/开发方案书_v2.md（产品愿景）→ docs/UserWorkflow-Design-v2.3.md（用户行为）→ **本文档（系统如何记录）** → docs/UI-Interaction-v2.3.md（如何展示）

---

## 0. Boundary & Principles（边界与原则）

### 0.1 四层位置

本文档是 CodeNarrator v2.3 规格体系第三层，定义**系统如何记录**：

```
方案书 v2.3（产品愿景：定位 / 原则 / 模块 / 质量标准）
        │
        ▼
UserWorkflow v2.3（用户行为规范：发生什么）
        │
        ▼
Runtime-State v2.3（本文档：系统如何记录——数据形状 / 状态 / 计算规则）
        │
        ▼
UI-Interaction v2.3（交互映射：如何展示）
```

依赖方向单向。任何冻结规则变更走 UserWorkflow 文档第 1 章修订登记表（Affected 注明本文档）。

### 0.2 文档边界

**本文档装**：JSON 形状 / 枚举 / 状态转移 / 派生标记计算规则 / 会话状态 / 存储契约。

**本文档不装**：

| 内容 | 权威位置 |
|------|----------|
| 内容 schema（script step 字段、Scene IR tagged union 等） | 方案书第七章 |
| 用户流程与行为（"发生什么"） | UserWorkflow 文档 |
| 展示层状态（徽标颜色、生成中显示等） | UI-Interaction 文档 |
| 实现设计（class / 算法实现） | M1 实现拆解 |
| Workspace 生命周期（项目删除/归档策略） | 工程底座（M8）定义，不属于本文档（C-016） |

### 0.3 三条铁律

**Rule-1（内容与生命周期分离）**：Runtime-State 不拥有内容字段，只拥有生命周期元数据。资产文档 = 外壳（版本/状态/依赖）+ content（内容归方案书 schema）。禁止出现 `narration + _status + _scene_dependency` 混合。

**Rule-2（Scene IR 不携带生命周期）**：Scene IR 只声明依赖（需要什么资产），不解释引用生命周期。Scene 不读 asset.status，不做 `if asset.status == "missing"` 判断（A-005）。

**Rule-3（状态固定三层）**：状态只有三层——Artifact State / Task State / System State。禁止第四层（如 `scene: generating/failed/waiting` 混入资产状态，A-004）。

### 0.4 术语

| 术语 | 定义 |
|------|------|
| 资产（Artifact） | 版本化对象：material/knowledge/outline/script/scene/preview/final |
| 事实字段 | 资产文档中持久化的字段（version/status/updated_at/generated_from/content） |
| 派生字段 | 由事实 + 依赖图 + 运行上下文计算出的字段，不持久化 |
| 当前指针 | `<name>.json`，指向最新版本 |
| 派生索引 | 派生字段的可重建缓存（如 stale_index.json），非 Source of Truth |
| 运行时实体（Runtime Entity） | 非资产但有生命周期与状态的运行时对象（Proposal/Session 等） |
| 依赖边 | `{from, to, version}` 三元组，声明下游生成时上游的版本 |
| 会话快照 | 会话恢复的最小持久化载体 |

---

## 1. Artifact Runtime Model（资产运行时模型）

### 1.1 资产存储结构（只存事实）

```json
{
  "artifact_id": "scene_003",
  "version": 5,
  "status": "approved",
  "updated_at": "2026-08-03T10:00:00Z",
  "generated_from": [
    { "artifact": "script", "version": 7 }
  ],
  "content": {}
}
```

- 事实字段：`artifact_id / version / status / updated_at / generated_from / content`
- **派生字段不进入资产文档**：stale / rewrite_requested / impact_scope / asset_requirement / change_preview（第 3 章）
- **独立文件资产**（material/knowledge/outline/script/scene/preview/final）：生命周期状态在外壳字段
- **嵌套资产**（script 内的 step）：生命周期状态在方案书 schema 对应字段（step.status），状态转移规则由本文档第 4 章定义；`approved_steps` 是派生视图（status=approved 的步集合），不是存储字段

### 1.2 权威状态枚举

```
draft | approved
```

**明确排除**（A-004）：

| 候选状态 | 归属 |
|----------|------|
| NeedConfirmation / 待确认重写 | 派生标记（4.1 / 3.2） |
| Generating | Task State（会话承载） |
| Error | System State（运行时） |

### 1.3 版本模型

- **不可变**：任何变更产生新版本，版本号单调递增（v1, v2, ...）
- **写时复制**：新版本写入 `versions/<name>_v<N>.json`，当前指针 `<name>.json` 更新指向
- **Restore**（用户发起）：创建新版本，内容 = 被恢复版本的副本（不做原地回滚）
- 版本是事实字段，是派生计算（stale）的输入，不可人工篡改

### 1.4 依赖边

- 依赖边必须携带**版本**：`generated_from: [{ "artifact": "<name>", "version": <N> }]`
- reference 边（scene → asset）：scene content 中声明 asset id（方案书 schema），运行时由依赖图扫描 content 的 reference 生成边 `{from: scene, to: asset, version: <生成时素材池版本>}`——边是运行时的，不写入 scene content
- 命名约定（2.2）即依赖声明，不建通用 DAG 引擎（A-006）

---

## 2. Entity Registry（资产类型注册表）

### 2.1 资产类型

| 类型 | 文件 | 内容（归方案书） | 生命周期位置 |
|------|------|------------------|-------------|
| material | `material.json` | 素材条目（含资产状态 requested/provided/verified） | 外壳 |
| knowledge | `knowledge.json` | 事实表/术语表（带源引用） | 外壳 |
| outline | `outline.json` | 章节 + 目的 + 秒数预算 | 外壳 |
| script | `script.json` | 章节 + 步（narration/purpose/visual_hint/duration/fact_refs/step.status；fact_refs 为 A-009 步→事实引用） | 外壳 + 步级（content 内） |
| scene | `scenes/scene_<step_id>.json` | Scene IR（tagged union + references） | 外壳 |
| preview | `previews/preview_<step_id>.html` | 渲染产物 | 外壳 |
| audio | `audio/audio_<step_id>.mp3` | voice/path/expected-actual duration/boundaries（M2 正式化，F-01） | 外壳 |
| subtitle | `subtitles/subtitle_<step_id>.srt` | text + timing（M2 正式化，F-01） | 外壳 |
| final | `final.mp4` 等 | 成片产物 | 外壳 |

- **audio/subtitle generated_from（M2，C-026）**：audio ← script 对应步；subtitle ← **audio 对应步**（字幕 timing 来自 TTS 边界；script 文本是语义来源，不是生成依赖——generated_from 记录生成依赖而非所有语义来源）
- **步内容的 audio 字段是派生资产指针（artifact_id，不带版本——版本由派生资产外壳的 generated_from 决定，C-006）**

### 2.2 命名约定

```
<type>_<step_id>     # scene_003, audio_003, subtitle_003
<name>.json          # 当前指针
versions/<name>_v<N>.json
```

### 2.3 固定类型依赖图

- **固定类型依赖图**（A-006）：类型间关系固定，实例间多对多（一个素材可被多场景引用、一个知识可影响多步）
- **固定类型依赖图 = 主生成链 ≠ 完整引用图**（C-002/C-026）：主生成链
  `material→knowledge→outline→script→{scene, audio→subtitle}→render`；
  script → scene 与 script → audio 并行（互不依赖）；subtitle 链式依赖
  audio（C-026，非平行）；scene 还引用 asset（非生成链引用）
- **非资产依赖**（template / design_token，renderer 私有配置）不在依赖图中：变更 → 重渲染而非失效传播（资产状态不变）
- 声明式依赖边（generated_from / reference），命名约定即依赖声明
- 不实现：任意 DAG 编辑、图搜索影响分析
- 实现：已知资产类型间的固定传播规则（2.4）

### 2.4 字段级传播规则表

| 变更 | 失效（stale） | 不失效 |
|------|--------------|--------|
| step.narration 变更 | 该步 scene / audio / subtitle | 其他步 |
| step.visual_hint 变更 | 该步 scene | — |
| step.duration_sec 变更 | 该步时间线数据（重排） | scene 内容 |
| 素材资产内容变更 | 引用它的 scene 的 **preview**（重渲染，scene IR 不失效）+ 画面-素材映射检查重跑 | scene IR |
| material 新版本 | knowledge | — |
| knowledge 变更 | outline | — |
| outline 变更 | script（全部步） | — |
| script 变更/restore | 全部 scene / audio / subtitle / preview | — |
| scene 变更 | 该步 preview | — |

通用规则：**上游当前版本 ≠ 依赖边记录的版本 → 下游 stale**。

---

## 3. Derived State Calculation（派生状态计算）

### 3.0 Derived State Principles（铁律）

```
- deterministic（确定性：同输入同输出）
- rebuildable（可重建：删除缓存不丢事实）
- non-authoritative（非权威：永远不是 Source of Truth）
- cacheable（可缓存：可加速、可过期）
```

计算管线：

```
Artifact Store + Dependency Graph + Runtime Context
                    │
                    ▼
        Derived State Calculator
                    │
                    ▼
              Runtime View
```

派生字段全部：不进入资产文档、可缓存、可删除、可重建。

### 3.1 stale 计算

```
规则：对每条依赖边 (from, to, version)：
      if current_version(from) != version:
          to → stale

示例：scene_003.generated_from = [{script, v4}]，script 当前 v5
      → scene_003 stale（scene.json 不修改）
```

- 缓存：`stale_index.json`（Derived Cache，可重建）
- 无人工标记/清除操作（M0 spike 的 mark_stale/clear_stale 在正式模型中不存在）

### 3.2 rewrite_requested 计算

```
规则：资产 status=approved，且被 pending 状态（未 accepted/rejected）的
      Revision Proposal 的影响集覆盖 → rewrite_requested = true
清除：提案 resolved（accepted → 资产重生成新版本；rejected → 不再被覆盖）
```

- 依赖：Proposal 状态（第 5 章）+ 影响集计算（3.4）

### 3.3 AssetRequirement 视图计算

```
输入：material content（条目 + 状态）+ 全部 scene content（references）
规则：条目状态 ∈ {requested, provided} 且（被任一 scene 引用 或 素材收集阶段声明需要）
      → 需求活跃（requested 时产生 MaterialRequest，见 5.2）
输出：[{asset_id, description, status, referenced_by, actions}]
```

- 是素材池上的**派生视图**，不是 Scene IR 字段（Rule-2 / A-005）

### 3.4 Change Preview（影响集计算）

```
输入：修改请求（目标资产 + 范围 step/chapter/document + 变更字段）
规则：按 2.4 传播规则表做闭包
      step 级：narration → {scene, audio, subtitle}
              visual_hint → {scene}
              duration → {时间线数据}
      chapter/document 级：范围内全部步 → 其下游
输出：受影响资产清单（影响范围）
```

### 3.5 Regeneration Planner 排序

```
规则：按依赖方向拓扑排序（上游先于下游）
示例：script → scene → audio/subtitle → preview
只处理：受影响（stale）资产；未受影响资产不重跑
```

---

## 4. State Transition Model（状态转移模型）

### 4.1 资产状态转移

| 当前 | 事件 | 目标 | 版本 |
|------|------|------|------|
| draft | 用户确认 | approved | 不变 |
| draft | 再生成（修改/反馈） | draft | +1 |
| approved | 修改确认（4.4 Workflow） | draft（受影响资产重生成） | +1 |
| approved | 无变更 | approved | 不变 |

- 确认 = 用户对当前版本的承诺（Workflow 3.5 / 4.4）
- approved → draft 仅发生在"修改确认后受影响资产重生成"；待确认期间资产保持 approved + 派生标记 rewrite_requested（3.2）

### 4.2 Execution State（执行状态，会话承载，不写资产）

**任务级**（Agent 任务生命周期）：

```
idle | running | waiting | completed | failed
```

- 示例：`scene_generation: running`——不写入资产文档
- 存活于会话内；中断后任务从任务头重跑（5.4）

**系统级**（运行时健康状态）：

```
normal | error
```

- error = 系统故障（渲染失败、文件缺失、LLM 调用失败等），需要人工处理
- 不写入资产文档；错误定位以 Activity 事件呈现（归 UI 文档）

### 4.3 三类状态分离（正式定义）

| 状态类别 | 状态 | 持久化 | 变更者 |
|----------|------|--------|--------|
| Artifact Lifecycle State | draft / approved | 资产文档（事实） | 版本变更 |
| Derived State | stale / rewrite_requested / asset_requirement | 计算视图（可缓存，不写资产） | 派生计算 |
| Execution State | 任务级 idle/running/waiting/completed/failed；系统级 normal/error | 会话 / 运行时（不写资产） | 执行过程 |

互不写入：资产状态不随任务变化（任务失败不改变资产状态）；执行状态不进入资产文档；派生状态永不作为事实字段。

---

## 5. Runtime Entities（运行时实体）

非资产实体：有生命周期与状态，但不进入版本号。

### 5.1 Proposal Entity

```
字段：proposal_id, type(creation|revision),
      target{artifact_id, step_id, field}, change_summary,
      scope(step|chapter|document), impact_set,
      candidate{old_value, new_value}, validation, status

生命周期：
created → proposed → accepted / rejected → discarded
```

- **payload / validation（A-007 + C-022）**：修订提案附带审批载体与约束检查结果
  - `target` 结构化定位：artifact_id（如 script）+ step_id（嵌套资产定位键）+ field
  - `payload`：审批载体（C-022，不叫 candidate——防 candidate.status 式污染）；
    revision = {old_value, new_value}；creation = 大纲内容
  - `validation` 语义分级（不虚假自动化 NO_INVENTED_CONTENT）：
    `entity_integrity` / `numeric_integrity` / `length_check` 确定性（pass）；
    `style_check` 半确定（warn）；`source_constraint` = checked（prompt 级约束 +
    人审兜底，不作语义判定）
  - 提案不携带模型内部评价（无 confidence / ai_reason）；校验失败 → 不产出提案

- **M1：会话级存在**（存于 Session Snapshot 的 pending_proposals），不落盘
  - accepted → 应用 → 资产新版本（Workflow 8.3）
  - rejected → 丢弃；理由/新要求进入当前会话上下文（feedback），不进入长期存储
- **M2+/M3+**：`proposal_archive/` 接口预留（Experience Learning Layer：偏好学习/Agent 个性化/决策模式分析）——Runtime-State 只定义接口，不实现学习

### 5.2 MaterialRequest Entity

```
派生自：AssetRequirement 视图（3.3）
字段：request_id, asset_id, description, actions, status
状态：open → resolved / skipped
动作：上传 human 资产（必须确认）| 使用 AI 示意（默认可用、可替换）| 跳过（占位符渲染，保持 open 可后补）
```

- 素材到位 → 素材池条目 provided；Release Gate 验证 → verified（第 7 章 Workflow）

### 5.3 Approval Transaction

两段式（高风险操作专用：出片/锁定素材等）：

```
propose（创建交易，等待）→ apply（用户确认后应用，落资产版本）/ cancel（拒绝）
```

- propose/apply 分离保证确认流；apply 前不产生任何变更（M0 spike 已验证机制）
- 与 Proposal 的关系：Approval Transaction 是高风险操作的强制两段式提案形态

### 5.4 Session Snapshot

```json
{
  "session_id": "s_001",
  "workspace_id": "project_01",
  "active_task_id": "scene_generation_003",
  "pending_proposals": [],
  "runtime_cursor": { "stage": "script_review", "step": "n_003" }
}
```

- **包含**：会话/项目标识、进行中任务指针、未决提案、运行时光标
- **不包含**：步级进度明细、token 偏移、LLM 内部状态（M1 不恢复 Agent 内部执行，只恢复"做到哪里"）
- 恢复：读取快照 → 恢复运行时上下文 → 继续未完成任务（任务从任务头重跑，资产版本不丢）

### 5.5 Quality Snapshot

```
quality/
├── current.json          # 最新检查的当前视图
└── archive/
    ├── check_001.json
    └── check_002.json
```

```json
{
  "snapshot_id": "check_001",
  "policy": "revision",
  "checked_at": "2026-08-03T11:00:00Z",
  "issues": [
    { "type": "fact_missing", "location": "step_03", "rule": "fact_check", "severity": "warning" }
  ]
}
```

- **QualityIssue = QualitySnapshot 中的记录项**，不维护实体生命周期（无 status/resolved 字段）
- **resolution 由快照间差异派生**：check_002 不再包含 check_001 的 issue → 已解决；无需状态转移
- 快照不可变，仅追加 archive；current.json = 最新快照视图
- 报告性数据，不进入 Artifact version（A-001 修订表一致）

---

## 6. Persistence Contract（存储契约）

### 6.1 workspace 目录结构（正式版）

```
workspace/<project>/
├── material.json / knowledge.json / outline.json / script.json   # 当前指针
├── scenes/          # scene_<step_id>.json
├── previews/        # preview_<step_id>.html
├── audio/           # audio_<step_id>.mp3（媒体文件，M2）
├── subtitles/       # subtitle_<step_id>.srt（M2）
├── assets/          # 素材文件（human 上传 / 示意产物）
├── versions/        # <name>_v<N>.json（不可变历史）
├── session/         # snapshot.json + material_requests.json
├── quality/         # current.json + archive/
├── stale_index.json # 派生缓存（可删除重建）
└── design_token.json
```

### 6.2 版本文件布局

- 写：`versions/<name>_v<N>.json`（不可变，不再修改）+ 更新 `<name>.json` 当前指针
- 读：优先当前指针；历史经 `versions/`
- N 单调递增；restore = 新版本 + 旧内容副本

### 6.3 派生索引

| 索引 | 内容 | 性质 |
|------|------|------|
| stale_index.json | 全部 stale 资产清单 | Derived Cache，可重建 |
| approved_steps | script 内 status=approved 的步 | 派生视图，不存储 |
| AssetRequirement 视图 | 需求活跃资产清单 | 派生视图（3.3） |

全部非 Source of Truth，删除不丢事实。

### 6.4 与 M0 Spike 的契约差异

| 项 | M0 Spike（雏形） | 正式契约 |
|----|------------------|----------|
| generated_from | 名字列表（无版本） | `{artifact, version}` 列表（1.4） |
| stale 管理 | mark_stale / clear_stale / stale_list | 不存在——纯计算 + 缓存（3.1） |
| 字段命名 | `_version / _updated_at`（下划线前缀） | `version / updated_at`（1.1） |
| versions/ 目录 | 保留 | 保留（6.2） |

---

## Appendix A：JSON Examples

```json
// 资产外壳（scene）
{
  "artifact_id": "scene_003",
  "version": 5,
  "status": "draft",
  "updated_at": "2026-08-03T10:00:00Z",
  "generated_from": [{ "artifact": "script", "version": 7 }],
  "content": { "type": "comparison", "items": [] }
}

// 素材池条目（material.json content 内）
{
  "asset_id": "asset_001",
  "description": "Claude Code 设置页面截图",
  "source_type": "human",
  "status": "requested",
  "path": ""
}

// Session Snapshot（session/snapshot.json）
{
  "session_id": "s_001",
  "workspace_id": "project_01",
  "active_task_id": "scene_generation_003",
  "pending_proposals": [],
  "runtime_cursor": { "stage": "script_review", "step": "n_003" }
}

// Quality Snapshot（quality/archive/check_001.json）
{
  "snapshot_id": "check_001",
  "policy": "release",
  "checked_at": "2026-08-03T11:00:00Z",
  "issues": [
    { "type": "fact_missing", "location": "step_03", "rule": "fact_check", "severity": "warning" }
  ]
}
```

## Appendix B：Transition Tables

| 资产状态 | 事件 | 目标 |
|----------|------|------|
| draft | 用户确认 | approved |
| draft | 再生成 | draft（v+1） |
| approved | 修改确认 | draft（v+1，重生成） |

| Proposal 状态 | 事件 | 目标 |
|---------------|------|------|
| created | 呈现给用户 | proposed |
| proposed | 用户接受 | accepted |
| proposed | 用户拒绝 | rejected |
| accepted / rejected | 处理完成 | discarded |

| 素材条目状态 | 事件 | 目标 |
|--------------|------|------|
| requested | 用户上传 / 使用示意 | provided |
| provided | Release Gate 验证通过 | verified |
| requested | 用户跳过 | （请求 skipped，条目保持 requested） |

| MaterialRequest | 事件 | 目标 |
|-----------------|------|------|
| open | 资产到位 / 使用示意 | resolved |
| open | 用户跳过 | skipped |

| Approval Transaction | 事件 | 目标 |
|----------------------|------|------|
| proposed | 用户确认 | applied（落资产版本） |
| proposed | 用户拒绝 | cancelled |
