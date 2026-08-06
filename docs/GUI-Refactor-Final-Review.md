# GUI Refactor Final Review

**日期**: 2026-08-06
**状态**: ARCHITECTURE ACCEPTED（用户裁决）
**关联**: GUI-Architecture-v1、ADR-002-GUI-AREA-ARCHITECTURE、A-041

---

## 1. 结论

GUI Refactor 完成从 **"页面堆叠式 WebUI" → "Agent 协作型 Creator Workspace"**
的架构迁移。旧世界（App.tsx 2215 行单文件 + Dialog 工作流 + Assistant
执行器）已删除；新架构（5 Area + WorkspaceContext/Router + Assistant
Intent 边界 + Transparency Layer）为唯一事实路径。

## 2. 迁移链（全链 ACCEPTED）

```
Workflow Model v0.1 → Information Architecture v0.1 → Interaction Spec v0.1
→ Wireframe v0.1 → GUI-Refactor-Plan v0.1 → 代码实施（Step 0-8D）
```

## 3. 实施验收矩阵

| Step | 内容 | 状态 |
|------|------|------|
| Step 0 | 投影契约（pending_modifications + modification API + tests） | ✅ |
| Step 1 | Shell（TopBar/WorkspaceStatusBar/ActivityStream/common） | ✅ |
| Step 2 | Router（WorkspaceContext/WorkspaceRouter/AreaNavigation） | ✅ |
| Step 3 | Workbench（Pending Routing + Project Identity） | ✅ |
| Step 4 | SceneDecision（Master-Detail + Accept 语义 + Audio 折叠） | ✅ |
| Step 5 | ProductionRuntime（Produce≠Regenerate + Quality 边界） | ✅ |
| Step 6 | MutationHandling（Request → Proposal → Approve + Correction 只读） | ✅ |
| Step 7 | NarrativeIntent（DirectionSummary/ChapterTree/IntentCheck） | ✅ |
| Step 8A | Legacy Boundary Cleanup（src/legacy 隔离 + App.tsx 转发层） | ✅ |
| Step 8B | Assistant（Intent-only：AssistantIntent 契约 + Chat 路由） | ✅ |
| Step 8C | Transparency Layer（SystemContextViewModel + Context Adapter + 四 tab） | ✅ |
| Step 8D | Legacy Removal（App.tsx + src/legacy 删除 + types 瘦身） | ✅ |

## 4. 验收目标对照（冻结清单）

| 目标 | 状态 |
|------|------|
| App.tsx 单文件职责拆解 | ✅ 删除 |
| 5 Area 架构落地 | ✅ |
| Workspace Router 唯一入口 | ✅ |
| Area Availability 契约化 | ✅（Locked Dialog + Workbench Routing） |
| Assistant 去执行化 | ✅（AssistantIntent 冻结；无 assistant.execute） |
| Mutation Request → Proposal → Accept 闭环 | ✅ |
| SystemContext Transparency Layer | ✅（ViewModel 隔离） |
| Dialog workflow 消除 | ✅（areas/ 无业务 Dialog；仅删除/危险确认） |
| Legacy 删除 | ✅ |
| Golden Path 验证 | ✅（897 pytest + 浏览器职责 5 路径） |

## 5. 关键设计收敛

1. **Pending Actions 一级概念**：三件套（scene_proposals/modifications/corrections）
   ——Derived User Attention Model，非 Source of Truth；工作台聚合展示、Area 处理权唯一
2. **Mutation 三层对象**：Request（意图）→ Proposal（候选+impact）→ Timeline
   Mutation（批准后）——Proposal before mutation（Beta 核心）
3. **Assistant 三入口**：mutation_request / explain_context / navigate_review
   ——决策永远在 Area 内人工完成
4. **Projection ≠ Domain Object**：pending_modifications 只给 attention item；
   SystemContextDrawer 只吃 ViewModel
5. **Produce ≠ Regenerate**：首次"开始制作"，版本重建"基于当前版本重新制作"

## 6. 验证基线

- pytest：897 passed（0 回归）
- vite build：通过
- 浏览器 Golden Path：修改意图→Mutation 路由 / Why?→Drawer / Approve 在
  Mutation / 调整方向在 Narrative / Production Locked Availability

## 7. 遗留说明

1. **产品增强（下一阶段，非本重构范围）**：Area Availability + Attention
   Routing + Recovery Guidance（状态驱动的工作流引导——如 Production
   Locked 时给出"缺少 Scene #12 确认 → [进入场景确认]"）
2. **工作树待处理**：README/stage0_scaffold（DeepSeek provider 文档，
   非 GUI 范围）、docs/RELEASE-NOTES-v0.1.0.md（v0.1 发布文档）、
   ChatGPT 参考图（永不进 git）
3. **GUI 存量 tsc 错误**（MUI v9 类型收紧）——vite build 验证为基线，不在本架构范围
4. **工作区数据**：Step 7 验收时换预设触发真实 LLM 重跑，preset 已恢复
   documentary_story，但下游 checkpoint stale——下次完整 Golden Path
   （Intent Change → Scene stale → Human confirm → Rebuild → Final）可作为
   v0.2 首条验收链
