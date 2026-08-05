# C-077 Product Navigation Boundary（产品导航收敛边界）

> 用户裁决 2026-08-05。上游：C-076 Workspace Projection Boundary（Workspace 内部收敛）
> 本边界解决 C-076 未覆盖的**顶层导航 + Runtime 双轨**问题。
> 下游：C-078 Beta Product Surface Freeze（Beta 用户表面 + 实施顺序）

---

## 一、背景：两个 Product Runtime 并存（诊断结论）

C-076 只收敛了 Workspace 内部，漏掉了顶层导航的旧视图。核查代码后确认：
**当前不是两个 UI 风格冲突，而是两个 Product Runtime 并存。**

| | 旧 Runtime（M1 会话工作区） | 新 Runtime（剧本工作区） |
|---|---|---|
| 工作区目录 | `workspace/demo`（src/agent/mcp_server.py:31，create_project/open_project 可切换） | `script_workspace/`（src/ui/script_api.py:30） |
| 数据链 | material → knowledge → outline → script → scene → audio → final | project_ir → scene_plan → audio_manifest → timeline → render_execution → final_artifact |
| UI 面 | 总览 / 步骤审阅 / 场景预览（左侧导航 3 入口） | Production Cockpit（剧本工作台） |
| 驱动 | `/api/state` 投影 + `/api/tools/*`（MCP 桥） | `/api/script/*` + M8 routers |

比"两个 UI"更严重的事实：

1. **两个运行时互不知道对方**——在剧本工作台跑完生产链，切到总览仍是"未开始"；在总览生成脚本，Story 区无反应。
2. **M6/M7 模块也双挂**——correction / quality / impact / plan / approval 在 script_api（`/api/script/correction/*`、`/quality/*`、`/production/*`）和旧投影 / MCP tools 各有一份。
3. **新界面自己指向旧视图**——App.tsx:944 Story 区 Request Revision 按钮文案："请在 M1 步骤审阅或修订流中发起——本视图不提供直接编辑"。

继续并存会直接破坏 Beta MVP 核心验证（Repo → 理解 → Story → Scene → Production → 修改 → Impact → Regenerate → Deliver）：
用户不知道自己进入的是哪条生产链。

## 二、收敛目标

> **CodeNarrator 只有一个用户生产入口，一个生产状态世界。**

```
CodeNarrator
│
├── Production Workspace   ← 唯一用户入口（原"剧本工作台"改名）
│   ├── Source            （Repo / README / Architecture / Files）
│   ├── Story             （Blueprint / Steps / Review）
│   ├── Scenes            （Scene Cards / Visual / Voice）
│   ├── Production        （Timeline / Render / Versions / Final Output）
│   └── Assistant         （Why? / What changes? / Proceed?）
│
└── Developer View（隐藏）
    ├── Agent Context Inspector
    ├── Quality Signals
    ├── Artifact Graph / 决策记录
    ├── Runtime Events
    ├── Legacy 素材 / 知识事实审阅
    └── Contracts
```

## 三、五条边界（冻结）

### 1. 唯一用户入口

- 左侧导航从 4 个入口收成 **1 个主入口：Production Workspace**（原"剧本工作台"改名，与 C-074 定位"Agent-driven technical content production IDE"一致——不是写稿工具）。
- 所有创作动作（导入、生成、确认、修改、产出）只能在 Production Workspace 内完成。
- 旧三视图（总览 / 步骤审阅 / 场景预览）**从导航摘除**，按第 2 条生命周期处理。

### 2. 页面生命周期

| 旧视图 | 处置 | 去向 |
|---|---|---|
| 总览（7 步 Pipeline 状态机） | **删除入口** | 概念收敛为 Production Workspace 顶部 **Project Progress Summary 状态条**（`Source ✓ / Story ✓ / Scenes 8/8 / Production v2 / Final Ready`，非独立页面）；素材/知识/决策记录降级 Developer View |
| 步骤审阅 | **合并** | Story 区内部 Tab：`Blueprint / Steps / Review`（Review = 只读旁白卡 + 批准 + 修订流，从旧视图迁移） |
| 场景预览 | **合并** | Scenes 区（Scene Cards 补全 Visual/Voice/Status 真实内容）+ Production 区（配音/字幕/SRT 迁移） |
| 剧本工作台 | **保留改名** | → Production Workspace |

### 3. Legacy Runtime 降级策略（甄别修正：不写 adapter）

- 核查结论：旧工作区是**开发期单会话目录，无真实用户数据**（Beta 用户未产生数据）。为不存在的数据写迁移 adapter 是过度工程。
- 处置：
  - 旧工作区目录 `workspace/demo` **冻结为 legacy 只读**，不再新建/写入；
  - `create_project / open_project / list_projects`（MCP tools 内）标注 legacy，GUI 停止调用；
  - **不做** 旧 Runtime → Workspace Runtime 数据迁移适配器；未来若有真实旧数据，按一次性迁移脚本处理，不进本边界。
- 能力迁移以**能力覆盖表**（第四节）为准——迁的是能力，不是数据。

### 4. Developer View 边界（扩充）

- C-076 Phase 5 的"系统内部"抽屉已在位（Agent Context Inspector / Quality Signals / Artifact Graph / Runtime Events）——不是新做，是**扩充**。
- 本次补充收进 Developer View 的证明层：
  - Legacy 素材列表 / 知识事实审阅（移除/恢复）
  - 决策记录（C-035 账本）
  - Legacy Runtime 状态（`/api/state` 只读视图，供技术用户查看旧链）
- 原则沿用 C-076 ①：这些是**产品可信度证明层**（类比 Chrome DevTools / Unreal Debug Panel / GitHub Actions logs），不是用户价值入口。

### 5. API 暴露范围（甄别修正：无 `/api/workspace/*` 前缀）

- 现状核查：不存在 `/api/workspace/*` 前缀。产品 API 实际是：
  - `/api/script/*`（workspace / scenes / production / compose / correction / quality）——产品 API
  - M8 routers：`/api/agent/*`、`/api/explain/*`、`/api/review/*`——产品 API（Assistant 入口）
  - `/api/events`（SSE）、`/api/media`（媒体服务）——基础服务
- **legacy 标注（保留端点，GUI 停止调用，文档标注）**：
  - `/api/state`（旧投影）
  - `/api/tools/*`（MCP 协议桥——**保留**：是 MCP 客户端/Agent 的执行通道，未来复用；降级的是 GUI 不再依赖它）
  - `/api/material`、`/api/upload`、`/api/export`、`/api/material/retry`（旧链端点）
- 注意：`/api/project/*` 前缀不存在，项目切换实际是 MCP tools 内 `create_project/open_project`。

## 四、能力覆盖表（旧链独有能力逐项裁决）

| 旧链独有能力 | 新工作台现状 | 裁决 |
|---|---|---|
| 知识事实审阅（移除/恢复） | 无 | 降级 Developer View（证明层） |
| 大纲版式选择 | preset 已替代（technical_explainer 等） | 删除（不迁移） |
| 批准 Step（M3 权威执行） | 无 | 迁入 Story · Review Tab |
| Voice / Visual 方向选择 | 无（Scenes 卡是占位文案） | 迁入 Scenes 区 |
| 配音生成 | Production 链已覆盖（audio） | 已覆盖 ✓ |
| 字幕生成 / SRT 查看 | 无 | 迁入 Production 区（Audio/Subtitle） |
| 决策记录（C-035 账本） | 系统内部抽屉已有 | 已在 Developer View ✓ |
| 素材管理 / 删除 | Source 区只有只读投影 | 降级 Developer View（Source 保留投影） |
| 7 步状态机 | Progress 概念缺失 | 收敛为顶部状态条（边界 2） |

## 五、实施阶段（2026-08-05 用户裁决：按感知优先级，顺序由 C-078 定义）

- **Phase 1-A 砍入口（最高优先级，不迁移能力）**
  1. 左侧导航 4 入口 → Production Workspace（唯一创作入口）+ Settings（占位）；
     Developer View 保留隐藏入口（"系统内部"按钮）
  2. 总览 / 步骤审阅 / 场景预览从导航摘除
  3. **本阶段不迁移任何能力**——避免同时维护新入口 / 旧入口 / 半迁移能力（风险最大）
- **Phase 1-B Project Progress Summary（顶部状态条）**
  回答"我的视频生产到哪一步"（Repository ✓ / Story ✓ / Scenes 8/8 /
  Production v2 / Final Ready）；不是 M1 7 步（素材→知识→大纲→脚本→
  画面→配音→导出）的恢复
- **Phase 1-C Story 收口**
  Story 区内部 Tab：Blueprint（Why/Problem/Solution/Demo）/ Steps / Review
  （Review = 批准 + 修订流迁移）；不用"步骤审阅"名字——"步骤"是工程语言
- **Phase 1-D Scenes 产品化**
  Scene Card 成为核心对象（Chapter / Purpose / Visual / Voice / Status /
  Timeline，连接 Script IR → Scene IR → Timeline IR）；
  补全 Voice/Visual 选择迁移；Production 区补字幕/SRT
- **Phase 2 Legacy 冻结**
  1. 旧工作区目录只读归档；create_project/open_project 标注 legacy
  2. `/api/state`、`/api/material` 等文档标注 legacy；GUI 调用清零
- **Phase 3 Demo 视频重跑**（C-076 ⑥ Beta Demo 唯一验证：CodeNarrator 自介绍视频 9 步流程）

## 六、验证

1. 左侧导航只有 1 个入口，全部创作动作在该入口内闭环（Beta 5 闭环：A Import / B Story / C Video / D Modification / E Deliver）
2. GUI 不再调用 `/api/state`、`/api/tools/*`、`/api/material`（legacy 清零断言）
3. 旧链 8 项独有能力逐项核销（按能力覆盖表：迁移的可用、降级的进 Developer View、删除的无入口）
4. 全量测试通过；Demo Scenario 流程顺畅

类型: 边界冻结（Product Navigation Boundary） | 涉及: GUI/App.tsx / src/ui/script_api.py / src/ui/server.py / docs（Spec-ChangeLog） | 状态: ✅ 已冻结（用户裁决 2026-08-05；实施前需用户对阶段计划另行裁决）
