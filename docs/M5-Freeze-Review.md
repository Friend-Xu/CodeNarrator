# M5 Freeze Review — Timeline Fact Correction 核销

> 日期：2026-08-05 | 状态：**FROZEN**（用户裁决 2026-08-05，Freeze Review 通过）

## 一、M5 四段交付状态

| 段 | 契约 | 状态 |
|----|------|------|
| M5-01 Timeline Fact Correction Contract | A-020 / C-048 | ✅ PASS（commit 50f0072） |
| M5-02 TimelinePatch Model | A-021 / C-049 | ✅ PASS（commit 940ab77） |
| M5-03 Timeline Correction Runtime | A-022 / C-050 | ✅ PASS（commit 485bfe1） |
| M5-04 Timeline Correction Review GUI | A-023 / C-051 | ✅ PASS（commit 2fbcd57） |

M5 的意义不是"增加修正功能"，而是**把"人参与生成链"闭合为受治理的反馈环**：

```
发现问题（人工观察 / 未来 M6 Quality Signal）
   ↓
Human Intent（用户提出修改意图）
   ↓
Correction Proposal（ProposalService，decision_origin=human）
   ↓
TimelinePatch（落盘 timeline/patches/，before/after + provenance）
   ↓
Human Confirm（accept → decision_log C-035）
   ↓
Timeline vN+1（ArtifactStore 版本化）
   ↓
render/final stale 单跳传播（C-036）
   ↓
重新生产（Regenerate）
```

## 二、核销项（F1~F6）

### F1：Timeline 没有特殊化 ✅

- Timeline 仍是普通 ArtifactStore artifact：根指针 `timeline.json` + `versions/timeline_vN.json` 平铺（无 Timeline 专属数据库/存储）
- 消费状态 `meta.applied_patches` 落 doc 层——TimelineIR content（时间事实层）零污染（C-050 ③）
- 无 Timeline 特殊权限、无特殊编辑流程；版本边/stale 传播与 script/scene/audio/render 完全同机制

### F2：Patch 是唯一修改路径 ✅

- 所有 timeline 修改只经 `src/modules/correction/runtime.py::apply_patch`（Timeline v1 + Patch → v2）
- 禁止直改：`timeline.items[3].start = xxx` 无任何入口——GUI 端点（M5-04）、CLI（script correct）、Proposal 接线（accept_correction）全部收敛到 apply_patch
- `before` 校验（C-050 ④）：target 当前窗口 ≠ patch.before → reject——外部直改会被拦截
- 唯一例外：`assemble_timeline`（M4-04 确定性重组装）——那是生成路径非修正路径，reconcile 内容不变不 bump

### F3：Human Governance 未绕过 ✅

- 所有修正走 `Preview → Proposal → Confirm → Apply`：propose_correction（decision_origin=human，schema Literal 冻结）→ accept_correction（apply 成功才 transition accepted → decision_log C-035）
- 不存在 GUI 按钮直改 artifact 的路径——M5-04 验收 C：请求/投影无 suggested 字段（无"系统知道答案"隐含）、pending 投影无 patch_id（Patch 不暴露给普通用户）
- 防线双保险：消费链（applied_patches 先于版本锚点）+ Proposal 状态机（accepted 不可再转）

### F4：Artifact Immutable Boundary ✅

- byte invariant（M5-03 验收 A）：apply 后 `script.json / scene_*.json / audio artifacts / audio_manifest / render 产物` 文件 hash 逐一不变；唯一变化 = timeline
- 浏览器真实验证：confirm 后 配音 v1 不变 → 时间线 v2 → 章节渲染/出片"需重做"（stale）
- 传播正确：timeline v2 → render/final stale；audio/scene/script 不 stale（非时间事实消费者，验收 B）

### F5：Correction 不等于 Editing ✅

- 允许（三类，R-T01~T03）：subtitle offset（subtitle_shift 纯平移）/ scene allocation（scene_duration_adjustment 章内重分配，audio 锚点不动）/ boundary alignment（audio_boundary_alignment start 对齐，Audio immutable）
- 禁止（C-051 八禁 + C-048 六不做）：rewrite script / change scene content / replace audio / reorder scenes / Timeline Canvas / Drag / Multi-track / Auto correction / AI suggestion
- GUI 是 Correction Review（审核建议入口），不是 Timeline Editor——无时间轴渲染、无拖拽、无波形编辑；用户看到"字幕偏移/场景时长调整/边界对齐"，不接触 patch_type/patch_id
- 滑坡红线（C-050）：未来若出现大量"拖动字幕/改镜头长度/重排场景/调整节奏"需求 → 不扩 Patch，重新评估是否进入视频编辑器领域

### F6：未来 Intelligence 边界 ✅（新增冻结条款）

- **M5 = Human Correction Infrastructure，不是 Automatic Correction Engine**
- 已冻结的支撑：C-051 ③ Suggested 不存在于 v0.1（suggested_start/suggested_end 隐含"系统知道正确答案"）；C-051 ⑦ 不包含自动检测、自动修正能力
- 自动检测/自动建议属于 **M6 Intelligence Layer**——届时仍需保持：AI 推荐，人确认（Suggestion → Human Proposal → Patch）

## 三、Freeze Review 边界（评审期不新增功能）

以下均不属于 M5 Freeze Review 范围（属 M6）：

- 自动检测问题（字幕错位检测、时长异常检测等）
- AI 修正建议 / 自动修正
- 批量修正 / 跨章节修正（M5 仅单 patch 章内）
- 视频编辑能力（M5 滑坡红线之外的一切）

Freeze Review 不演变为持续开发。

## 四、M6 方向（Quality Intelligence——先可观测性，后智能）

M5 后最容易犯的错误是立刻加"AI 自动发现问题"。顺序应为：

```
M5 Freeze
   ↓
M6 Observability / Intelligence（Quality Signals → Quality Report，非自动修改）
   ↓
未来：Correction Suggestion Engine（AI 推荐，人确认）
```

M6-01 Production Intelligence 输入（已有 Artifact Graph + Quality Signals）：

- 音频时长异常（vs 脚本预期）
- subtitle boundary 覆盖率
- scene 空白时间 / allocation 异常
- render failure pattern
- stale propagation graph

输出：**Quality Report（观察），不是自动修改**——M5 的 Human Confirm 治理链保持。

## 五、状态

```
M5 Timeline Fact Correction
Status: FROZEN（2026-08-05 用户裁决，Freeze Review 通过，F1~F6 核销）

M4 Media Production System   ✅ Frozen（801ef84）
M5 Timeline Fact Correction  ✅ Frozen（A-024）
```

后续：M6-00 Quality Intelligence Contract（先契约后开发——Quality Signal Model → Quality Report Projection → Suggestion Engine 未来）。
