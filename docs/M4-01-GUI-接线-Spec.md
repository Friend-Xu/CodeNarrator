# M4-01 GUI 接线规格（v1.0 冻结）

> 2026-08-04 | 定位：**M4-01 Render Pipeline 的第一部分——GUI 创作链缺口补齐**
> 状态：**FROZEN（用户裁决 2026-08-04，APPROVED FOR IMPLEMENTATION）**
> 前序：M3-Architecture-Framework.md（M4 Interface Contract）、UI-Interaction-v2.3.md、UserWorkflow-Design-v2.3.md
> 本文只定义 GUI 侧接线；M4-01 后端 Render Pipeline（Render Manifest → Media Generation）另文冻结

---

## 1. 背景：GUI 创作链断裂审计（2026-08-04 实测）

按创作链逐段核对当前 GUI（总览/步骤审阅/场景预览），**4 个生产环节无界面入口**：

| 环节 | 用户操作 | GUI 现状 | 涉及工具 | Authority |
|------|---------|---------|---------|-----------|
| 1. 素材输入 | 新项目第一件事：放入 GitHub URL / 文档 | **无入口**；且 collect 只收本地路径，浏览器无法提供（零工程操作禁令 §5.4） | collect_material | public |
| 2. 生成脚本 | 大纲确认后 | **无按钮**（脚本资产卡是死的） | write_script | public |
| 3. 生成并确认场景 | 脚本之后 | **无按钮** | propose_scene / accept_scene | public / human |
| 4. 导出 | 媒体就绪后 | **无按钮** | propose_finalize / apply_finalize | public / human |

后半段（声音/视觉/配音/字幕/修订/批准）GUI 已完整（M2/M3 接线）。结论：GUI 是"后半程决策控制台"，不是完整创作工作台。

**核心价值**：本规格不是"补按钮"，而是完成 M3 Decision Governance 到用户可用创作闭环的入口连接——不破坏 M3 治理边界（Proposal 仍是唯一决策容器，C-027 保持）。

## 2. 冻结裁决（用户 2026-08-04）

| 编号 | 裁决 |
|------|------|
| D1 | 素材来源 = **URL + 文件上传**；文本粘贴不纳入（Material Input v1） |
| D2 | 场景生成入口 = **仅场景预览页**；步骤审阅页 Step 卡不挂（Scene 有独立 Decision Surface，C-031） |
| D3 | 导出 = **只显示状态**；不提前展示渲染链接/路径（Render Manifest 未冻结） |
| D4 | 缺失环节 = **只显示第一个**；事项卡是 NextActionProjection，不是状态机 |
| D5 | 左侧垂直导航 = **登记 UI-Interaction 冻结布局**；导航是空间结构，非流程阶段映射 |

补充冻结（用户裁决附注）：

- **Material provenance**：Artifact 保留 source metadata（source_type / source_reference / collected_at），**禁止** download_path / local_path / cache_path 进入 Artifact（C-010 一致：Artifact 保持语义，不暴露工程实现）
- **Overview 事项卡**：Action Projection，不是 workflow state（UI 不拥有流程逻辑）
- **Navigation**：空间结构，不代表生产流程

## 3. 冻结范围

**做**（4 入口 + 1 后端接口 + 1 事项区扩展）：

- E1 素材输入入口（URL + 文件选择）
- E2 生成脚本入口
- E3 场景生成与确认入口（propose → 候选 Dialog → accept，同 voice/visual 模式）
- E4 导出入口（propose → 确认 Dialog → apply，E-001~E-005 保持）
- B1 后端素材收集接口（GUI 可用，不暴露路径）
- O1 Overview 待处理事项区扩展（第一个缺失环节事项卡，NextActionProjection）

**不做**（Non-goals）：

- 文本粘贴素材（D1 裁决，未来走独立 Change）
- 步骤审阅页场景生成入口（D2 裁决）
- 导出渲染产物展示（D3 裁决，等 M4-01 Render 后端）
- Render Pipeline 后端（另文）、Timeline（M4-02）、Scene 降级（M4-03）、Provenance（M4-04）
- 大纲附注确认（WF 3.3 延后项）、步进生成呈现（WF 3.4 以事件流部分满足）
- 任何新的决策容器（C-027 保持）
- 直接内容编辑 / 聊天框 / 流程箭头导航（UI-Interaction §5.4 三条禁令保持）
- 导航项映射流程阶段（①素材→②脚本→③场景→… 禁止）

## 4. 入口规格

### 4.1 素材输入 E1（Overview）

- **触发**：总览页顶部"添加素材"按钮 → Dialog（URL 输入框 + 文件选择器）
- **交互流**：输入 → B1 接口收集 → 投影刷新（素材包摘要：标题/事实数；知识摘要可见）
- **约束**：不暴露本地路径（§5.4 禁令）；错误消息用户化（"无法访问该地址"而非路径/堆栈）
- **来源形式（D1）**：URL（GitHub repo / markdown 直链）+ 文件上传；**无文本粘贴**

### 4.2 生成脚本 E2（Overview）

- **触发**：脚本资产卡空态 / 缺失环节事项卡 →"生成脚本"
- **前置**：outline 已确认（approved）；未确认 → 按钮禁用 + 提示"先确认大纲"
- **工具**：write_script（public，无参数）
- **交互流**：点击 → 生成（按钮 loading，事件流显示 VersionCreated）→ 投影刷新 → 步骤审阅页可读
- **幂等**：脚本已存在（v≥1）→ 按钮语义为"重新生成"（升级版本，触发下游 stale——依赖链既有语义）

### 4.3 场景生成与确认 E3（场景预览页）

- **触发（D2）**：仅场景预览页，画布上方"生成场景"按钮（Step 粒度：当前选中 Step）
- **前置**：script 存在（依赖链 C-026）；无 scene 资产才可生成（有 scene → 走修订流，不重复创建）
- **工具**：propose_scene（public）→ 候选 Dialog（scene type + body 摘要）→ accept_scene（human，confirmed: true）
- **交互流**：完全复用 voice/visual 候选 Dialog 模式（M3 Phase 2 已验证）——GUI → Proposal → Human Confirm → Artifact

### 4.4 导出 E4（Overview）

- **触发**：总览页底部"导出"区（final 资产卡 + 导出按钮）
- **前置**：audio/subtitle 已生成（dependencies 校验由 propose_finalize 承担，失败即提示原因）
- **工具**：propose_finalize（public）→ 确认 Dialog（展示风险 high + 依赖清单，同现有确认 Dialog 模式）→ apply_finalize（human，confirmed: true）
- **交互流**：apply 成功 → final 资产卡显示 approved + 决策历史新增条目（C-035 ledger 自动）
- **产物展示（D3）**：final 卡只显示状态（Approved / Decision: human confirmed / Updated timestamp）；**无** Download / Open Video / File Path / Render URL——等 M4-01 Render 后端冻结

### 4.5 后端素材收集接口 B1

- **形态**：新增 `POST /api/material`（multipart：file 字段 或 form：url 字段）
- **后端逻辑**：url → 收集到 `<workspace>/assets/imports/` 临时区（GitHub repo 走**现有 SourceCollector 语义**，markdown 直链走下载；**复用现有 collector，不新造下载器**）→ 调 collect_material → material + knowledge 资产（generated_from 带版本，C-010 保持）
- **Provenance 边界（用户裁决附注）**：Material Artifact 只保留
  ```
  content:  extracted material
  metadata: source_type / source_reference / collected_at
  ```
  **禁止** download_path / local_path / cache_path 进入 Artifact（C-010 一致）
- **约束**：超时与大小上限（防挂起）；失败不落资产（素材收集失败不污染——E-005 语义延续）；下载内容不进 LLM 上下文（WF 3.1 素材池语义保持）
- **Authority**：public（与 collect_material 一致）；不引入 confirmed 要求（生成类非决策）

## 5. Overview 待处理事项区扩展 O1

- **原则**：不引入流程箭头（§5.4 禁令）；资产状态卡保持"无箭头"（UI-Interaction §2.1 写死）
- **模式（用户裁决附注）**：**NextActionProjection**——只做 `findFirstMissing()`，不是状态机（禁止 `MaterialCard.status = waiting` 式 UI 流程逻辑）
- **派生**：按依赖链（material → outline → script → scene → media → final）自顶向下找第一个缺失环节，只显示对应事项卡：
  - 素材未收集 →"添加素材"卡（E1）
  - 大纲未确认 → 既有"生成大纲候选"卡（已有）
  - 脚本未生成 →"生成脚本"卡（E2）
  - 场景未确认 →"生成场景"卡（E3，跳转场景预览页）
  - 媒体未生成 / 未导出 →"导出"卡（E4）
  - 全部完成 → 显示"创作完成"态
- **实现注记（非冻结项）**：media 按 step 粒度（audio_n_001/subtitle_n_001），缺失判定粒度实现时细化（建议：场景级首个缺失，任一 step 的 audio 缺失即显示"生成配音"卡）
- **数据来源**：既有投影（assets 列表含 status/version/stale）已足够，**无需新增后端投影字段**

## 6. 实施顺序（用户裁决）

按风险排序，不一次写四个入口：

- **Phase 1（闭环入口）**：B1 /api/material → E1 素材卡 → E2 脚本生成按钮（从 0 到 Script 的断点）
- **Phase 2（M3 治理接线）**：E3 场景 Proposal GUI + Accept 流（验证 GUI → Proposal → Human Confirm → Artifact）
- **Phase 3（出口）**：E4 导出 Dialog（只接 propose_finalize / apply_finalize，不接渲染产物）

## 7. 文档同步（C-038 登记后执行）

- **Spec-ChangeLog-v2.3.md**：登记 **C-038 M4-01 GUI Production Entry Boundary**（类型：边界冻结，状态：✅ 已冻结）
- **UI-Interaction-v2.3.md**：§1.4 Application Shell 冻结布局（Left Navigation / Center Workspace / Right Context）+
  Non-goal：导航不映射流程阶段
- **UserWorkflow-v2.3.md**：无正文变更（3.1/3.4/3.6 已定义这些环节，本次为落地）

## 8. 验证

1. 浏览器全 GUI 旅程：添加素材 → 生成大纲 → 采用 → 生成脚本 → 生成场景 → 确认 → 声音/视觉 → 配音 → 字幕 → 导出 → final approved（**全程无 API/Agent 调用**）
2. 权限：accept_scene / apply_finalize 走 confirmed 校验（无 confirmed → 403 保持，M3 Phase 4 不破坏）
3. 失败态：URL 不可达 / 无大纲点脚本 / 无音频点导出 → 按钮禁用或错误提示，不落脏资产
4. 回归：既有 339 tests + verify 模板全链
