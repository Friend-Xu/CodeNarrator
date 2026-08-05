# C-079 Phase 1-B Product Progress Summary Implementation Contract

> 用户裁决 2026-08-05。上游：C-077 / C-078（入口收敛 → 用户如何理解生产状态）。
> Phase 1-A 解决"删掉两个世界"；Phase 1-B 建立"用户看到的新世界"——
> 这是 CodeNarrator 第一层产品语言的定义。

---

## 一、定位

### Product Progress Summary

不是：

- ❌ M1 七步 Pipeline（素材→知识→大纲→脚本→画面→配音→出片）
- ❌ Runtime Stage Monitor
- ❌ Build Log
- ❌ Agent Context Inspector

而是：

> 用户视角的 Production Workspace 当前状态摘要。

回答："我的技术视频现在生产到哪里？"

## 二、Scope（允许）

**A. 顶部状态条**——Production Workspace 顶部（SectionHeading 下方、三栏上方）：

```
┌──────────────────────────────┐
│ Repository ✓ Story ✓ Scenes │
│ 8/8 Production v2 Final ✓   │
└──────────────────────────────┘
```

**B. 状态来源**：必须来自现有 Workspace Projection（`/api/script/workspace`）：
workspace / generation_context / checkpoint / review / scene_plan /
production（audio/timeline/render/final）/ 唯一例外见第四节（scenes 已确认数）。

**C. 状态计算**：纯投影层——`Facts → Progress Summary → UI`。
前端实现位置不限（App.tsx 内纯函数或独立文件），必须是**无副作用的派生函数**。

## 三、明确禁止

- ❌ **恢复 M1 状态机**：不得出现 ①素材 ②知识 ③大纲 ④脚本 ⑤画面 ⑥配音 ⑦出片
- ❌ **显示工程状态**：Whisper/TTS/Render worker/Agent context/Patch queue 等属于 Developer View
- ❌ **产生事实**：Progress Summary 只能 read / derive / display；
  不能 approve / trigger / modify / repair（A5 强制）

## 四、数据映射冻结（2026-08-05 甄别：与现有 projection 字段逐项对齐）

| UI 状态 | 来源（冻结） | 实际字段（核查） | 甄别 |
|---|---|---|---|
| Repository | source/project metadata | `generation_context.input_source` 存在 且 `checkpoint.stages.normalize == "done"` | ✓ 可用，不新增 |
| Story | blueprint / story artifact | `checkpoint.stages.compile_storyboard == "done"` 且 `review` 非空 | ✓ 可用，不新增 |
| Scenes 8/8 | scene_plan confirmed scenes | `scene_plan` chapters[].steps[] 总数（total）+ **confirmed 数缺失** | ⚠️ 后端唯一新增：`scenes: {confirmed, total}` 只读派生（数 `scene_<step_id>` 资产 + scene_plan steps 总数），不写版本、不触 Runtime |
| Production v2 | timeline/render version | `production.render.version`（render done 时）/ `production.timeline.version`（未渲染时） | ✓ 可用，不新增；`stale` 时标"需重做" |
| Final Ready | final_artifact status | `production.final.done` + `production.final.stale` | ✓ 可用，不新增 |

**关键语义**（用户裁决）：

- 不绑定文件存在：`final.mp4 存在 ⇒ Final Ready` 是错误；
  正确是 `final_artifact` 资产状态（done/stale）驱动。
- `final_artifact` pending（未生成）时**不得**显示 Final Ready。

## 五、状态模型冻结

不叫 `PipelineStatus`——叫 **`ProductionProgressSummary`**（用户投影，非 Runtime 状态）：

```typescript
type ProgressStatus = 'ready' | 'missing' | 'pending' | 'stale'

type ProductionProgressSummary = {
  repository: { status: ProgressStatus }   // ready: normalize done + input_source；否则 missing
  story: { status: ProgressStatus }        // ready: compile_storyboard done + review 非空；否则 missing
  scenes: { completed: number; total: number }  // 后端只读字段 scenes.confirmed / scene_plan 总数
  production: { version: string | null; status: ProgressStatus }
    // version = "v{n}"（render.done→render.version；否则 timeline.done→timeline.version；否则 null）
    // status = ready（有版本且不 stale）/ stale（版本 stale）/ pending（无版本）
  final: { status: ProgressStatus }
    // ready: final.done && !final.stale；stale: final.done && final.stale；pending: 未 done
}
```

## 六、验收标准

| 验收 | 标准 | 验证方式 |
|---|---|---|
| **A1 Projection Only** | Progress Summary 生成前后 artifact 版本不变 | 后端测试：调 `/api/script/workspace`（含新 scenes 字段）前后 `ArtifactStore.current_version` 全等；前端派生为纯函数 |
| **A2 No Legacy Dependency** | 不存在 `/api/state` / old pipeline / M1 steps 依赖 | GUI source grep + 浏览器 Network 检查 |
| **A3 Version Correctness** | timeline v1 → v2 显示 `Production v2`（不是 "updated"） | 后端测试：timeline 重生成后 projection version==2；浏览器 smoke |
| **A4 Final Status Correctness** | final_artifact pending 时不显示 Final Ready | 浏览器 smoke（未 compose 前显示 pending） |
| **A5 UI Boundary** | 状态条只能 view；无 click→execute / regenerate / approve | 代码检查：状态条元素无执行类 onClick |

## 七、实施范围

**允许修改：**

- frontend：Production Workspace 布局（顶部状态条）、Progress 组件、派生函数（纯投影层）
- backend：**仅** `_projection()` 新增只读字段 `scenes: {confirmed, total}`
  （数 scene 资产 + scene_plan steps；不写版本、不触 Runtime）

**禁止修改：** runtime / artifact schema / pipeline / agent / approval / 旧组件删除。

## 八、提交规范

```
feat: Phase 1-B Production Progress Summary
```

类型: 边界冻结（Phase 1-B Implementation Contract） | 涉及: GUI/App.tsx / src/ui/script_api.py（仅只读字段）| 状态: ✅ 已冻结（用户裁决 2026-08-05；实施需按契约单独授权）
