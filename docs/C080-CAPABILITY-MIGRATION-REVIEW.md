# C-080 Capability Migration Review（能力迁移盘点）

> 用户裁决 2026-08-05。上游：C-077（能力覆盖表初判）/ C-078 / C-079。
> 性质：**盘点（Review），不是实施契约**——Phase 1-C 与前两阶段不同：
> 1-A 删除入口降低复杂度；1-B 新增状态投影不改变生产能力；
> 1-C 把旧 Runtime 中仍有价值的用户能力重新安置到 Production Workspace。
> 最大风险：把旧 Runtime 概念搬进新 Workspace，两个世界重新复活。
> 本盘点回答：哪些能力属于产品能力，哪些只是旧 Runtime 实现痕迹。

---

## 一、审查维度（每项能力回答 5 问）

1. **用户价值**：Beta MVP 旅程（Import → Story → Scenes → Production → Modification → Deliver）是否需要？
2. **数据事实来源**：依赖 Artifact / Projection / Runtime state / MCP tool / 临时 UI state？无稳定事实来源不迁入。
3. **新区归属**：只能进入 Source / Story / Scenes / Production / Assistant / Developer View 之一——**不能新增第七区**。
4. **API 调整分类**：A 类纯 UI 投影（frontend only，可直接做）/ B 类已有 API 缺字段（read-only projection extension，需单独登记）/ C 类需修改 Runtime（runtime/artifact/pipeline，Phase 1-C 禁止，重新裁决）。
5. **裁决**：保留为产品能力（迁入）/ 降级 Developer View / 删除。

## 二、Capability Migration Matrix（8 项，2026-08-05 代码事实核查）

| # | 能力 | 用户价值 | 数据事实来源（核查） | 新区归属 | API 分类 | 裁决 |
|---|---|---|---|---|---|---|
| 1 | **Step Approval**（approve_step） | 修改环节需要"确认"语义，但新链确认已由 scene accept（Proposal 链）承担 | **写 M1 script 资产 step.status**（src/services/script.py:302 update_content）——**驱动旧 Runtime** | — | **C 类** | **禁止迁移**。新链无 M1 script 资产，approve 无对应物；Beta 若需 Story 级确认 = 新功能（Story Review Proposal 确认），另行裁决 |
| 2 | **Voice Direction**（chooseVoice） | Scene Design 的一部分（用户提示：Voice 属于 Scene Card，不是工具调用） | 新链 audio_runtime `resolve_voice_identity`（provider.py:91）：script_ws 的 voice_identity 资产（不存在）→ **preset.voice_direction 确定性映射**（style→voice_id）→ 默认。旧 voice_identity 资产在旧工作区，新链读不到 | Scenes | **A 类** | **迁入：Scene Card Voice 展示**（投影 preset.voice_direction：style/speed/emotion）；"选择声音"= 换 preset（已有 change_preset）——不迁移 chooseVoice 工具调用 |
| 3 | **Visual Direction**（chooseVisual） | 同上，Scene Design 部分 | 新链 preset.visual_direction 参数（投影已有）+ scene 资产 visual_goal/shot_plan（project_ir nodes 投影已有） | Scenes | **A 类** | **迁入：Scene Card Visual 展示**（visual_goal/shot_plan + preset.visual_direction）——不迁移工具调用 |
| 4 | **Subtitle / SRT 查看** | Production 环节需要看字幕 | **timeline 资产已有 subtitle track**（timeline_assembly assembly.py:160，boundaries projection 非 LLM）——`_timeline_projection` 已返回 tracks | Production | A/B | **迁入：A 类**（前端渲染 timeline subtitle track 预览）；SRT 文件导出如需 = B 类只读端点，单独登记 |
| 5 | **配音生成入口** | Production 环节需要音频 | 生成入口已覆盖：**Run Production Chain**（audio→timeline→render，已有）；**音频试听断链**：media 端点只服务旧工作区（server.py:294），新链 audio 在 script_ws/audio/artifacts/，且 audio_manifest 无 path 投影 | Production | **B 类** | **生成入口已覆盖 ✓**；试听需 B 类：media 端点扩展服务 script_ws/audio/ + audio stage 加 path 只读字段（文件服务扩展，非 Runtime 修改） |
| 6 | **素材管理**（material API） | Beta 旅程无素材池概念（workspace 创建即输入源） | 旧链 materialize（material artifact + 知识提取），新链无对应 | Developer View | — | **删除**（甄别修正 C-077：Beta 用户无旧链数据，Developer View 展示空 legacy 无意义——不迁移，旧链目录冻结即可） |
| 7 | **知识事实审阅**（review_knowledge_fact） | 同上，新链无 knowledge 概念（normalize → project_ir） | 旧链 knowledge artifact，新链无对应 | Developer View | — | **删除**（同甄别修正） |
| 8 | **决策记录**（C-035 ledger） | 治理溯源（信任证明），Beta 次要 | 新链 ProposalService 已有 proposal 记录（scene accept / correction 已走）；accepted 历史未投影 | Developer View | B 类 | **延后 Beta 后**：script_api 加只读 proposal history 投影（B 类，需单独登记）——Beta 期间系统内部抽屉保持现状 |

## 三、两个重点审查（用户指定）

### 1. Step Approval —— 最大风险，确认 C 类

- 核查：`approve_step` 写 M1 script 资产 step.status（`update_content`，版本不变）——**确实驱动 Runtime**。
- 新链若恢复 "Story → Approve button → Pipeline continue" = 把 M1 Pipeline 思维搬回 Workspace（C-078 明确禁止）。
- **裁决：不迁移**。新链的"确认"语义由 scene accept（Proposal 链，C-042）承担——Scene 确认即 Story 方向确认。若 Beta 旅程需要 Story 级显式确认，那是新功能（Story Review 的 Proposal 确认），需单独契约。

### 2. Voice / Visual Direction —— Scene Design，不是工具调用

- 不迁移 `chooseVoice() / chooseVisual()` 按钮（会变成配置面板）。
- 新产品语言：**Scene Card 的 Scene Design 展示**：
  ```
  Scene Card
  Visual: [Architecture Diagram] [Code Animation]
  Voice:   [Professional] [Conversational]
  ```
- 数据全部已在投影（preset.voice_direction / preset.visual_direction / scene visual_goal+shot_plan）——A 类纯 UI。
- "更换声音/视觉方向" = 换 preset（已有），不进 Scenes 区做独立选择器。

## 四、API Impact List

| 类别 | 变更 | 说明 |
|---|---|---|
| A 类（无 API，纯 UI） | Scene Card Voice/Visual 展示 | preset 参数 + scene 元数据已投影 |
| A 类（无 API，纯 UI） | Subtitle 预览 | timeline tracks 已投影 |
| **B 类（read-only 扩展，需单独登记）** | media 端点服务 script_ws/audio/ + audio stage path 字段 | 音频试听（文件服务扩展，非 Runtime 修改） |
| B 类（read-only，延后） | proposal history 只读投影 | 决策记录（Developer View，Beta 后） |
| C 类（禁止） | Step Approval 迁移 | 驱动旧 Runtime，Phase 1-C 不做 |
| 删除 | 素材管理 / 知识事实审阅 | 无 Beta 数据价值，旧链目录冻结 |

## 五、Migration Boundary（冻结）

**Phase 1-C allowed：**

- ✅ GUI（Scene Card 补全 Visual/Voice/Status 真实内容、Subtitle 预览）
- ✅ Projection（B 类 read-only 扩展需单独登记：media 文件服务 + audio path 字段）

**Phase 1-C forbidden：**

- ❌ Runtime / Artifact / Pipeline / Agent 修改
- ❌ 恢复 Step Approval 类 Pipeline 确认流
- ❌ 新增第七区
- ❌ 引入新测试框架（Frontend Validation Infrastructure 另立契约）

## 六、结论（进 Phase 1-C Implementation Contract 的候选）

1. **Scene Card 产品化**（A 类）：Visual / Voice / Status 真实内容（数据已有）
2. **Subtitle 预览**（A 类）：timeline subtitle track 展示
3. **音频试听**（B 类，单独登记）：media 端点扩展 + audio path 投影

**延后 Beta 后**：Step Approval 重新表达（Story Review Proposal 确认）、决策记录只读投影、素材/知识 legacy 清理。

类型: 能力迁移盘点（Capability Migration Review） | 涉及: docs（盘点结论）| 状态: ✅ 已冻结（用户裁决 2026-08-05；Phase 1-C 实施契约需在此基础上单独冻结）
