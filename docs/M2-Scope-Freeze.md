# M2 Scope Freeze

> M2 Architecture Review 文档 4/4 | 2026-08-03 | 状态：草案待审
> 基线：M1 Creator Workspace v2.3 FROZEN（Decision: GO）

---

## 1. M2 定位

**Runtime Foundation**——在 M1 冻结的 Storyboard 认知模型上，补齐运行时稳定性与第一项媒体能力（音频）。

```
M1 Storyboard 创作闭环（FROZEN）
    ↓
M2 Runtime Foundation
    ↓
M3 Creation Intelligence（Scene/Voice/Visual Proposal 挂 Storyboard Unit，C-024）
    ↓
M4 Storyboard Compiler → Media Timeline → Render
```

## 2. 包含（✅）

| 项 | 文档 | 关键裁决 |
|----|------|---------|
| Session Recovery | M2-Runtime-Recovery-Spec | 恢复决策上下文，不恢复执行上下文（Level 1 必须 / Level 2 光标谨慎 / Level 3 重新生成） |
| Quality Layer | M2-Quality-Layer-Spec | QualitySnapshot = Runtime Entity（belongs_to artifact_version）；observation 非 authority；不参与生成门禁 |
| Audio Runtime | M2-Audio-Runtime-Boundary | AudioSegment = audio 派生资产投影视图；segment timing；duration feedback；Edge TTS（v1 保留）+ SentenceBoundary 字幕 |
| 字幕 | （Audio Boundary 第 4 节） | subtitle_<step_id> 派生资产，以 TTS 真实边界为准（修 v1 字幕问题） |
| Export 基础 | （M1 两段式 demo 扩展） | propose_finalize / apply_finalize 硬化（非纯 demo） |

## 3. 不包含（❌，明确排除）

```
❌ Timeline IR / Track / Clip / Sync Graph        （C-023：渲染层投影，M4）
❌ Timeline Editor / 时间轴 UI                   （C-023 / C-025：用户编辑 Storyboard 单元，非时间线）
❌ Media Composition / 多轨组合                  （M4）
❌ Agent Planner（SDK Agent 编排）               （M3）
❌ Voice 管理/偏好/多 voice 混合                 （M3+）
❌ Quality 门禁（自动审核）                      （C-020：Human Approval 是唯一裁决）
❌ 执行恢复（checkpoint/resume 状态机）          （Recovery Spec Level 2 边界内仅光标指针）
```

## 4. 依赖顺序（M2 内部）

```
1. Runtime Persistence Review（Entity inventory——Recovery 前置）
2. Session Recovery（Level 1 强化 + Level 2 光标）
3. Quality Layer（依赖 Recovery 稳定后的 Runtime 状态）
4. Audio Runtime（依赖 Quality 观察层：duration 差异消费）
5. Export 硬化（依赖全部）
```

依赖逻辑：Audio 与 Quality 都消费稳定的 Runtime 状态（用户裁决的依赖顺序）。

## 5. 与 M1 冻结契约的一致性

| M1 冻结项 | M2 影响 |
|-----------|---------|
| C-023 Storyboard 认知模型 | AudioSegment 挂 Storyboard Unit（step.audio 指针），不引 Timeline |
| C-024 最小创作决策单元 | Voice/Visual Proposal（M3）挂 Storyboard Unit——M2 不引入 |
| C-025 UI 只发 Intent | duration 差异仅投影观察，决策经 Proposal |
| C-020 Human Approval 唯一裁决 | Quality 不阻断 |
| C-021 Session 承载 Proposal | Recovery 以 snapshot 为决策上下文源 |

## 6. M2 完成判定（草案）

- 重启恢复：Proposal/MaterialRequest/光标（Level 1+2）
- QualitySnapshot 生成 + 投影（不阻断）
- 音频生成 + duration 反馈 + 字幕（TTS 真实边界）
- Export 两段式硬化
- 全量回归（M1 259 + M2 新增）

## 7. 变更通道

M2 期间任何触及 M1 冻结契约的变更 → **F-xxx Freeze Exception**（理由 + 影响 + 用户批准）。文档级修订 → C-xxx 登记。
