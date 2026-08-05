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

## 四、数据映射冻结（2026-08-05 甄别 + 审查落回：与现有 projection 字段逐项对齐）

| UI 状态 | 来源（冻结） | 实际字段（核查） | 甄别 |
|---|---|---|---|
| Repository | source/project metadata | `generation_context.input_source` 存在 且 `checkpoint.stages.normalize == "done"` | ✓ 可用，不新增 |
| Story | blueprint / story artifact | `checkpoint.stages.compile_storyboard == "done"` 且 `review` 非空 | ✓ 可用，不新增 |
| Scenes 8/8 | scene_plan confirmed scenes | `scene_plan` chapters[].steps[] 总数（total）+ **confirmed 数缺失** | ⚠️ 后端唯一新增：`scenes: {confirmed, total}` 只读派生（数 `scene_<step_id>` 资产 + scene_plan steps 总数），不写版本、不触 Runtime。**不得扩展** generated/rendered/reviewed/approved/failed——会把 Scene 状态机暴露到产品层；Beta 阶段用户只需要"Scene 设计是否完成" |
| Production v2 | timeline/render version | `production.render.version` / `production.timeline.version` | ✓ 可用，不新增。**实现优先级：render.version → timeline.version fallback，不两个同时显示**（"Timeline v2 / Render v1" 属 Developer View） |
| Final Ready | final_artifact status | `production.final.done` + `production.final.stale` | ✓ 可用，不新增 |

**关键语义**（用户裁决）：

- 不绑定文件存在：`final.mp4 存在 ⇒ Final Ready` 是错误；
  正确是 `final_artifact` 资产状态（done/stale）驱动。
- `final_artifact` pending（未生成）时**不得**显示 Final Ready。

## 五、状态模型冻结（2026-08-05 审查落回：用户冻结版 schema）

不叫 `PipelineStatus`——叫 **`ProductionProgressSummary`**（用户投影，非 Runtime 状态）：

```typescript
type ProductionProgressSummary = {
  repository: { ready: boolean }   // ready: normalize done + input_source
  story: { ready: boolean }        // ready: compile_storyboard done + review 非空
  scenes: { confirmed: number; total: number }  // 后端只读字段 scenes
  production: { version?: string } // "v{n}"：render.version 优先，timeline.version fallback；均无则缺省
  final: { ready: boolean }        // ready: final.done && !final.stale
}
```

**不得加入** Runtime 语言：

- ❌ `status: "running" / "failed"`
- ❌ `progress: 73%`
- ❌ `current_stage: "rendering"`

### 交互规则

状态条是**当前生产状态摘要**，不是步骤导航：

- ✅ 允许：hover 查看来源（Tooltip）；click 跳转对应区域（scrollIntoView，不执行任何动作）
- ❌ 禁止：click 触发生成 / 批准 / 修复；不得做成 "Repository → Story → Scenes → Production → Final ↑点击进入下一步"
```

## 六、验收标准

| 验收 | 标准 | 验证方式 |
|---|---|---|
| **A1 Projection Only** | Progress Summary 生成前后 artifact 版本不变 | 后端测试：调 `/api/script/workspace`（含新 scenes 字段）前后 `ArtifactStore.current_version` 全等；前端派生为纯函数 |
| **A2 No Legacy Dependency** | 不存在 `/api/state` / old pipeline / M1 steps 依赖 | GUI source grep + 浏览器 Network 检查 |
| **A3 Version Correctness** | timeline v1 → v2 显示 `Production v2`（不是 "updated"） | 后端测试：timeline 重生成后 projection version==2；浏览器 smoke |
| **A4 Final Status Correctness** | final_artifact pending 时不显示 Final Ready | 浏览器 smoke（未 compose 前显示 pending） |
| **A5 UI Boundary** | 状态条只能 view；无 click→execute / regenerate / approve | 代码检查：状态条元素无执行类 onClick |
| **A6 Fixture Matrix**（2026-08-05 重定义） | 验证状态模型对**不同事实状态**的投影正确性（非某次生成流程的成功性）：Case 1 Empty（input_source=null → 全缺省）/ Case 2 Understanding（normalize done → Repository ✓）/ Case 3 Story（compile_storyboard done + review → Story ✓）/ Case 4 Production（scenes 8/8 + render v1 → Scenes 8/8 · Production v1）/ Case 5 Final stale（done+stale → 不显示 Ready）；+ A3 场景（timeline v2 + render v1 stale → Production v2） | vitest fixture（GUI/progress.test.ts，7 case） |

## 七、Phase 1-B 完成标准（2026-08-05 冻结）

**必须完成：**

- ✅ Progress Summary Projection API（`scenes: {confirmed, total}` 只读字段）
- ✅ `deriveProgress` 纯投影函数（GUI/progress.ts，独立可测模块）
- ✅ 顶部状态条 UI（view only：hover 来源 / click 定位，无执行动作）
- ✅ Empty / Partial / Complete / Stale fixtures（Fixture Matrix）
- ✅ 无 runtime 修改 / 无 artifact 修改 / 无创建流程依赖

**不属于 Phase 1-B（禁止混入）：**

- ❌ 创建流程优化
- ❌ LLM 生成验证
- ❌ Demo 数据准备
- ❌ workspace 初始化重构

> 原则（用户裁决）：状态条是现有 Workspace 事实的只读投影；**不得为了让 UI 看起来完整而制造新的 demo 状态**——"为了 Demo 数据调整 projection"正是双 Runtime 并存问题的根源。

## 八、实施范围

**允许修改：**

- frontend：Production Workspace 布局（顶部状态条）、Progress 组件、派生函数（纯投影层）
- backend：**仅** `_projection()` 新增只读字段 `scenes: {confirmed, total}`
  （数 scene 资产 + scene_plan steps；不写版本、不触 Runtime）

**禁止修改：** runtime / artifact schema / pipeline / agent / approval / 旧组件删除。
**Phase 1-B 只解决 Progress Summary**——不得顺手合并 Story/Scenes/Production 其他 UX 调整。

## 九、提交规范

```
feat: Phase 1-B Production Progress Summary
```

类型: 边界冻结（Phase 1-B Implementation Contract） | 涉及: GUI/App.tsx / src/ui/script_api.py（仅只读字段）| 状态: ✅ 已冻结（用户裁决 2026-08-05；实施需按契约单独授权）
