# CodeNarrator Beta MVP Scope v1.0（范围冻结）

**日期**: 2026-08-05
**前提**: M10 Freeze Review 通过（A-040/C-075）——架构阶段结束，不新增架构模块

## Beta 验收标准（用户裁决）

> **一个技术创作者第一次打开 CodeNarrator，能不能在 30 分钟内
> 产出一个专业技术视频。**

验证对象是用户价值闭环，不是架构（架构已证明）：

```
输入 GitHub Repo → 生成技术视频 → 修改一个章节 → Agent 解释影响
→ 重新生成 → 输出最终视频
```

---

## Beta 必须（8 项）

| # | 用户能力 | 用户动作 | 内部对应 | 现状 |
|---|----------|----------|----------|------|
| 1 | Repo 导入 | 粘贴 URL | M1 Source Collector | ✅ 已实现 |
| 2 | 自动生成视频大纲 | 看结构 | M1/M2 planner | ✅ 已实现 |
| 3 | Script / Scene 编辑 | 修改讲解 | M3 Scene Governance | ✅ 已实现 |
| 4 | Timeline 查看 | 看时间线 | M4 Timeline IR | ✅ 已实现 |
| 5 | 生成视频 | 点生成 | M4 Render + Final Composition | ✅ 已实现（真实 mp4 产物） |
| 6 | 修改章节 | 改一章重做 | M5 Timeline Correction | ✅ 已实现 |
| 7 | Impact Explanation | 改之前看影响 | M7 + M8 Explanation | ✅ 已实现 |
| 8 | Assistant | 直接问 AI | M8-03 Conversational Review | ✅ 已实现 |

**注**: Beta 必须项全部已有架构支撑——本 Scope Freeze 的意义是
**确认范围**（不新增模块），剩余工作集中在打磨：
Workspace UX 收敛 + Demo Scenario（P3）。

## Beta 暂缓（5 项）

```
❌ 多 Agent
❌ 自动优化
❌ 自动发布
❌ 自动修复
❌ 自动决策
```

这些不进入 Beta——它们是未来产品策略（M10 F4：自动化权限是
产品策略非功能列表），不是当前用户价值。

---

## 范围纪律

1. **不新增架构模块**（M10 Freeze Review 延续，不做 M11~M13）
2. **不改治理语义**（M3~M10 冻结边界：Proposal/Approval/Correction/
   Evaluation/Autonomy 全部按已冻结契约运行）
3. **新增工作只属于**：Workspace UX 收敛 / Demo Scenario / 用户
   旅程打磨（30 分钟闭环）
4. **判定标准**：任何候选工作先问"它帮助 30 分钟产出视频吗？"，
   不帮助 → 不做

---

## 核心体验三件（Beta 交付形态）

### 1. Workspace 入口

```
Project
 ├── Source
 ├── Script
 ├── Scenes
 ├── Timeline
 ├── Assets
 └── Production Assistant
```

### 2. Production Assistant（不是聊天机器人）

三个核心动作：

```
Why?           查看原因
What changes?  查看影响
Proceed?       进入审批
```

### 3. 一个成功 Demo

用 CodeNarrator 生成 CodeNarrator 自我介绍视频（P3）——最强验证。
