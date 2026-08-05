# Production Intelligence Contract — M7 v0.1（M7-00）

> 日期：2026-08-05 | 状态：**FROZEN（契约冻结，实现未开始）** | 登记：A-029 / C-056

## 定位

> M7 不改变生产事实，只投影生产事实，让人和 AI 理解当前状态、影响范围和下一步行动。

```
              Existing Production System

Script → Scene → Audio → Timeline → Patch → Render → Artifact

              M7 Projection Layer

State Projection
        ↓
Impact Analysis
        ↓
Regeneration Plan
        ↓
Execution Approval
```

## 三条原则

1. **M7 不改变生产事实**（projection-only）——避免智能层侵入事实生产链（C-056-1）
2. **M7 不拥有 Artifact 状态**——ArtifactStore 是唯一事实源，M7 只消费（C-056-2）
3. **Regeneration Plan 不等于 Automation**——计划与执行分离（C-056-3）

## M7 与 M6 边界

| 层 | 回答的问题 | 例子 |
|----|-----------|------|
| M6 | "这个修改是否合理？" | correction proposal / patch validation / semantic consistency |
| M7 | "这个修改发生后，生产系统受什么影响？" | affected / stale / plan |

例：Timeline patch（segment 03 text changed）：

```
affected:
 ├─ audio
 ├─ timeline render
 └─ final composition

stale:
 ├─ render_execution:v1
 └─ final_artifact:v2

plan:
 rerun render
 rerun composition
```

## M7-01 State Projection（契约）

- **不重新建状态系统**——直接消费 ArtifactStore：`stale_edges()` / `is_stale()` / `dependents()`（M4-04 C-044 已内置）
- M7 不拥有状态
- 投影形状：

```ts
interface ProductionStateProjection {
  artifacts: ArtifactState[]
  staleArtifacts: ArtifactState[]
  activePipeline: PipelineState
}
```

## M7-02 Impact Analysis（契约）

- 不是 `change -> execute`，是 `change -> impact graph`
- 形状：

```ts
interface ImpactReport {
  sourceArtifactId: string
  affectedArtifacts: string[]
  staleArtifacts: string[]
  severity: "local" | "pipeline" | "full"
}
```

- 例：字幕 patch → `local: timeline segment`；`pipeline: audio / render / final`

## M7-03 Regeneration Planning（契约）

- **plan 不是执行**：禁止 `plan.apply()`，只能 `plan.preview()`
- 形状：

```ts
interface RegenerationPlan {
  steps: {
    stage: string
    reason: string
    input: string[]
    output: string
  }[]
}
```

- 例：

```
Reason: timeline changed by patch M6-xxx

Steps:
1. run_audio            because: audio_manifest stale
2. run_render_execution because: timeline changed
3. run_final_composition because: render artifact updated
```

## M7-04 Execution Approval（契约）

- **不创造新的 runtime**——复用已有 `run_audio` / `run_timeline` / `run_render_execution` / `run_final_composition`（M4，checkpoint 门控 + 幂等）
- M7 只是：Approval Event → existing CLI/runtime
- 形状：

```ts
interface ExecutionApproval {
  planId: string
  approvedBy: "user"   // 禁止 approvedBy: "ai"——执行权永远属于用户（C-056-4）
  approvedAt: string
}
```

## AI 在 M7 的角色

可以：

- ✅ 读取 ProductionState / ImpactReport / RegenerationPlan
- ✅ 解释（"为什么需要重新渲染"）
- ✅ 建议（"建议执行 step 2-4"）

不能：

- ❌ apply patch
- ❌ approve execution
- ❌ trigger production

## C-056-1~5 决策记录

| 编号 | 决定 | 原因 |
|------|------|------|
| C-056-1 | M7 is projection-only | 避免智能层侵入事实生产链 |
| C-056-2 | M7 不拥有 Artifact 状态 | ArtifactStore 是唯一事实源 |
| C-056-3 | Regeneration Plan 不等于 Automation | 计划与执行分离 |
| C-056-4 | Execution Approval 是人工边界 | 保持 Human-in-the-loop |
| C-056-5 | 未来 Automation 只能作为 M8 | 权限：read graph / read report / create proposal；NO APPLY |

## 生产能力确认（2026-08-05 核查）

系统已跨过节点：**AI Video Tool → AI Assisted Production System**。

普通工具：`input → generate → output`
本架构：`Artifact Graph → observe → explain → propose → human approve → execute existing pipeline`

核查事实（script_workspace）：script → scene_plan → audio_manifest v1（2 章 mp3）→ timeline v2（含 M5 patch 消费链）→ render_execution v1（ffmpeg 真实 mp4 ×2）→ final_artifact v2（video.mp4 3.2s）；checkpoint 全链 done；727 tests。

## 后续实现顺序

```
M7-00 Contract
      ↓
M7-01 State Projection
      ↓
M7-02 Impact Analysis
      ↓
M7-03 Regeneration Planning
      ↓
M7-04 Execution Approval
      ↓
M8 Automation Exploration（未来：read graph / read report / create proposal；NO APPLY）
```

保持原则：**M7 增加系统可理解性，不增加系统自主修改权。**
