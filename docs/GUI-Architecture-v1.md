# GUI Architecture v1

**版本**: v1.0（2026-08-06，GUI Refactor 架构收敛定稿）
**状态**: ACCEPTED
**关联**: ADR-002-GUI-AREA-ARCHITECTURE、GUI-Refactor-Final-Review、A-041

---

## 1. 运行路径（唯一入口）

```
index.tsx
   ↓
WorkspaceApp（GUI/src/app/WorkspaceApp.tsx）
   ↓
WorkspaceProvider（projection/runtime/ui/actions——refreshWorkspace/emitActivity）
   ↓
Shell：TopBar + WorkspaceStatusBar + Main（AreaNavigation + WorkspaceRouter）
        + AssistantPanel（常驻）+ ActivityStream（底部条）
```

不存在第二入口。App.tsx 已删除（旧 ScriptWorkspaceView / M1 容器 / legacy Dialog）。

## 2. 目录结构（职责即结构）

```
GUI/src
├── app/          WorkspaceApp（根壳）/ WorkspaceContext（投影+导航状态）/ WorkspaceRouter（Area switch）
├── areas/        5 Area（业务动作唯一归属）
│   ├── Workbench           pending routing + project identity
│   ├── NarrativeIntent     创作方向 + Story Blueprint + Intent Consistency
│   ├── SceneDecision       场景提案 + 确认
│   ├── MutationHandling    提案生命周期
│   └── ProductionRuntime   生产链执行
├── components/
│   ├── global/    TopBar / WorkspaceStatusBar / AssistantPanel / SystemContextDrawer / ActivityStream
│   ├── navigation/ AreaNavigation（5 Area + Availability 徽章 + Locked Dialog）
│   └── common/    Stack / StatusChip / SectionHeading / PreviewCanvas / labels
├── hooks/         useAssistant / useMutationFlow / useNarrativeIntent / useProductionRuntime /
│                  useSceneDecision / useAreaAvailability / usePendingActions
├── lib/           systemContext（Context Adapter）
└── types.ts       契约单一来源（ScriptProj 依赖图 + Workspace + Assistant + SystemContext）
```

## 3. 数据流（Projection First，ADR 2.2）

```
Backend Domain
     ↓
Projection（/api/script/workspace、/production/state、/modification/{id}…）
     ↓
Hooks（薄壳：fetch 投影 + 动作调用后端；refreshWorkspace 响应即投影）
     ↓
Area / Global 组件（纯渲染 + 动作按钮）
     ↓
SystemContextDrawer（只吃 SystemContextViewModel——Adapter 构建）
```

GUI 不产生业务事实：不重算 duration/version/stale，不自行重建状态。

## 4. 导航契约（Transition Contract）

```
navigateArea(area, { reason, focus, filter })
reason: user_navigation | pending_action | assistant_context | status_indicator
```

- 所有 Area 切换必须经 navigateArea（禁止 setArea 直设）
- Contextual Transition（任务连续性跳转）允许；Navigation Mesh（自由导航）禁止
- Area Availability：Active / Attention / Available / Locked
  （Locked 不是 disabled——点击显示原因 + 前置条件 + Workbench Routing）

## 5. 事件与活动流

- Event 分级：primary（用户需要知道，展开提示）/ secondary（只进历史）
- ActivityStream = Event Log 非 Notification Center——只记录系统事件，
  不承载对话或 Agent 思考
- Assistant 常驻面板 = 当前交互上下文；ActivityStream = 历史事件流（职责分离）

## 6. 跨 Area 冻结

| 动作 | 归属 | 禁止方 |
|------|------|--------|
| Approve 修改提案 | MutationHandling | Assistant / SystemContext / Workbench |
| Produce/Regenerate | ProductionRuntime | SceneDecision / NarrativeIntent |
| 调整创作方向 | NarrativeIntent | Assistant（只发 intent） |
| 场景确认 | SceneDecision | Workbench（只路由） |

## 7. 与后端契约的对应

| GUI 概念 | 后端投影 |
|----------|----------|
| pending actions 三件套 | pending_scene_proposals / pending_modifications / pending_corrections |
| Mutation 提案 | GET /modification/{id} + POST /modification/{id}/reject |
| Production 状态 | GET /production/state（Artifact Graph 投影） |
| 质量摘要 | quality.report（snapshot，非实时） |
| Assistant 对话 | POST /agent/conversation（无状态；action 只进治理） |

## 8. 版本说明

- GUI 用 vite build 验证（tsc 存在 MUI v9 存量类型错误，不在本架构范围）
- 浏览器验证基线：5 Area 导航 + Golden Path 职责路径（Mutation 路由 /
  Why? Drawer / Approve 在 Area / 调整方向在 Area / Production Locked Availability）
