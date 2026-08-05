# C-078 Beta Product Surface Freeze（Beta 产品表面冻结）

> 用户裁决 2026-08-05。上游：C-077（入口/Runtime 收敛）。
> 本冻结不是新功能，只确认"Beta 用户看到什么"。

---

## 一、动机

C-077 解决入口与 Runtime 分裂；本冻结解决**产品心智模型**：

> 以前系统是"按 M1~M10 架构演进出来的能力集合"；
> 现在必须变成"用户完成一次技术视频生产任务的唯一工作流"。

当前最大风险不是缺能力，而是**能力过多导致产品模糊**。
C-078 把 Beta 用户表面压缩到最小可理解集合。

## 二、冻结：Beta 用户表面（3 块）

```
用户世界：

1. Production Workspace（唯一创作入口）
   Source / Story / Scenes / Production / Assistant

2. Developer View（Debug only，隐藏入口——沿用 C-076 "系统内部"抽屉）

3. Settings（导航层入口；内容可先占位，Beta 期最小化）
```

## 三、明确不属于 Beta Surface（仍存在，不暴露）

```
❌ Pipeline        （总览 7 步状态机）
❌ Step Workflow   （步骤审阅——工程语言）
❌ Artifact Graph  （版本图）
❌ Quality Dashboard
❌ Agent Context
❌ MCP Tools
```

这些是**产品可信度证明层**（Developer View 内）或**架构内部件**，
不属于 Beta 用户的工作流入口。

## 四、实施顺序（C-077 Phase 1 微调，按用户感知优先级）

**Phase 1-A 砍入口（最高优先级）**
- 左侧导航 4 入口 → Production Workspace（唯一创作入口）+ Settings（占位）
- Developer View 保留隐藏入口（"系统内部"按钮）
- **本阶段不迁移任何能力**——避免同时维护新入口/旧入口/半迁移能力（风险最大）

**Phase 1-B Project Progress Summary（顶部状态条）**
- 回答"我的视频生产到哪一步"：
  `Repository ✓ / Story ✓ / Scenes 8/8 / Production v2 / Final Ready`
- 不是 M1 7 步（素材→知识→大纲→脚本→画面→配音→导出）的恢复

**Phase 1-C Story 收口**
- Story 区内部 Tab：Blueprint（Why/Problem/Solution/Demo）/ Steps / Review（批准 + 修订流迁移）
- 不用"步骤审阅"名字——"步骤"是工程语言，用户构建的是技术叙事

**Phase 1-D Scenes 产品化**
- Scene Card 成为核心对象：Chapter / Purpose / Visual / Voice / Status / Timeline
  （连接 Script IR → Scene IR → Timeline IR，CodeNarrator 最大差异化）
- 补全 Voice/Visual 选择迁移；Production 区补字幕/SRT

**Phase 2 Legacy 冻结 / Phase 3 Demo 视频重跑**（C-077 不变）

## 五、验证

1. Beta 用户表面 = 3 块（Production Workspace / Developer View / Settings）
2. ❌ 清单（Pipeline/Step Workflow/Artifact Graph/Quality Dashboard/Agent Context/MCP Tools）无用户入口
3. 全部创作动作在 Production Workspace 内闭环（Beta 5 闭环：A Import / B Story / C Video / D Modification / E Deliver）

类型: 边界冻结（Beta Product Surface） | 涉及: GUI/App.tsx（导航层）| 状态: ✅ 已冻结（用户裁决 2026-08-05）
