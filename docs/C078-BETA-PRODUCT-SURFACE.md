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

## 五、Phase 1-A Implementation Contract（2026-08-05 补充，用户审查通过 2026-08-05）

本契约把 Phase 1-A 从方向级描述冻结为可验收的实施范围。
**C-078 是 Surface Freeze，不是 Implementation Authorization**——实施前必须按本契约单独授权。

### Scope

**允许：**

- ✅ 导航收口（左侧 4 入口 → Production Workspace + Settings）
- ✅ 默认入口切换（启动 `/` → Production Workspace，不再落到 overview）
- ✅ Legacy View 隔离（`LEGACY_VIEWS = ["overview", "review", "scene"]` 过渡标记：
  存在代码 / 不可导航 / 不可作为默认入口 / 不可产生新数据）
- ✅ Settings 最小壳（仅 Application / Version / Project Info，
  **不提供生产配置**——不得长成 配置中心（preset/workspace/model/pipeline））

**禁止：**

- ❌ 删除旧组件
- ❌ Runtime 修改（旧会话工作区不动）
- ❌ API 修改（/api/state、/api/tools/*、/api/script/* 均不动）
- ❌ 数据模型修改
- ❌ 能力迁移（Voice/Visual/批准/字幕 等留在旧视图，Phase 1-C/D 再做）

### 实施约束（2026-08-05 用户审查补入，不扩大范围）

1. **Navigation Source 单一（A0）**：导航定义只在 App.tsx 一处；
   Legacy View 不得加入 navigation registry（不得出现第二份导航数组 / sidebarItems）。
2. **Legacy Runtime Access**：Production Workspace 五区 UI 不得调用
   `/api/state`、`/api/tools/*`、`/api/material/*`（MCP tools 保留不动，仅 Workspace UI 不调用）；
   验证 = 浏览器 Network 检查 + GUI source grep。
   旧视图支撑代码（loadState / SSE / callTool）保留但**按 routing 条件化**
   ——Legacy View 不可达时不触发，旧 Runtime 不产生新数据（A3）。
3. **Settings 字段冻结**：只允许 Application / Version / Project Info；
   禁止 Model / Pipeline / Agent / Runtime / Quality / Generation 字段——
   Settings 是产品信息，不是生产控制面。
4. **A4 逐区检查（扩大）**：Source 不跳 Material Manager / Knowledge Runtime；
   Story 不跳 Step Workflow；Scenes 不跳 Scene Preview Legacy；
   Production 不跳 Old Export Pipeline；Assistant 不跳 MCP Tool UI。

### Acceptance

| 验收 | 标准 |
|---|---|
| **A0 Navigation Ownership** | 导航配置单一来源（App.tsx）；Legacy View 不在 navigation registry |
| **A1 Navigation** | 用户看到导航只有 Production Workspace / Settings |
| **A2 Entry** | 启动 `/` 直接进入 Production Workspace |
| **A3 Legacy Isolation** | overview/review/scene：存在代码、不可导航、不可作为默认入口、不可产生新数据（routing 条件化后 /api/state 等不再被触发） |
| **A4 Workspace Integrity** | 五区（Source/Story/Scenes/Production/Assistant）无回跳旧 Runtime 入口（含隐藏入口如 Story 区 Request Revision 按钮）；Workspace UI 不调用 legacy API（Network 检查 + grep） |
| **A5 Build** | `npm run build` 通过 / backend tests 全过 / browser smoke（导航 + 默认入口 + Settings 壳） |

### 提交规范

```
feat: Phase 1-A Navigation Consolidation
```

提交前检查：工作树只有 Phase 1-A 代码变更；无 Runtime/API/数据模型文件变化；无 docs 混入（除非测试发现契约需更新）。

## 六、验证

1. Beta 用户表面 = 3 块（Production Workspace / Developer View / Settings）
2. ❌ 清单（Pipeline/Step Workflow/Artifact Graph/Quality Dashboard/Agent Context/MCP Tools）无用户入口
3. 全部创作动作在 Production Workspace 内闭环（Beta 5 闭环：A Import / B Story / C Video / D Modification / E Deliver）

类型: 边界冻结（Beta Product Surface） | 涉及: GUI/App.tsx（导航层）| 状态: ✅ 已冻结（用户裁决 2026-08-05）
