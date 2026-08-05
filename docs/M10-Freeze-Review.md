# M10 Freeze Review — Agent Safety & Control Layer 边界核销

**核销日期**: 2026-08-05
**登记**: A-040（Spec-ChangeLog） / C-075 Agent Control Boundary Finalization
**范围**: M10 不需要重新设计，只做一次边界核销
**定位声明**: M10 是**最后一个基础架构增强**，不是新的平台化起点——后续
进入 Product Capability Review → Beta MVP。

---

## F1 Agent Permission Boundary — ✅ PASS

Agent 可以（read / explain / summarize / simulate / create request /
create proposal），不可以（modify Artifact / apply Patch / execute
Runtime / fake Approval）。

| 证据 | 位置 |
|------|------|
| Agent Context（M8-01，纯引用 Projection） | src/modules/agent_context/ |
| Conversational Review（M8-03，action_request 不执行） | src/modules/agent_review/ |
| Capability Registry 权限模型（mode/actor） | src/modules/autonomy_boundary/registry.py |
| Boundary Matrix（execute 档全禁） | src/modules/autonomy_boundary/matrix.py |
| 验证 | tests/test_agent_review.py（F1~F7）、tests/test_autonomy_boundary.py（F1/F4）全过 |

结论：Agent 的能力边界由 M8 上下文/对话层 + M10 权限层双重结构性约束
（schema extra="forbid" 拒绝 execute/apply/patch/approved），非运行时
约定。

---

## F2 Capability Registry 单一来源 — ✅ PASS

不存在 M7 CAPABILITY_REGISTRY 与 M10 AutomationCapability Registry
双维护——M10 的 action 字段**单源派生**自 M7-03 CAPABILITY_REGISTRY
（build_autonomy_registry），权限模型（mode/actor）是本层声明。

```
Capability Registry（M7-03 动作映射唯一表）
        |
        |----> Regeneration Plan（M7-03 引用 action）
        |----> Approval（M7-04 引用 action）
        |----> Simulation（M10-03 diff.action 引用）
        +----> Agent View（M10-01 权限视图，action 派生）
```

验证：tests/test_autonomy_boundary.py::TestF2NoAutomatic::
test_single_source_with_m7_registry（断言 M10 视图 == M7 表）✅

结论：未来新增能力只加 M7-03 表一项，权限视图自动派生——避免能力
漂移（两处各写各的 action 字符串）。

---

## F3 Simulation Boundary — ✅ PASS

Simulation 是 "What would happen?" 不是 "Do it"。

- 允许：描述性 Diff（timeline v2 / render v2 / estimated impact）
- 禁止：execute() / apply() / commit()（schema 结构性排除）

验证：tests/test_autonomy_boundary.py::TestF3SimulationNoExecute
（hash invariant + run_* 零调用 + diff 描述性 + 无执行语义键）✅

结论：Simulation 落盘 runtime/simulations/（Projection 可删重建），
只承载 `expected_effect` 推演（如 "run_render_execution →
render_execution v1 → v2"）；Human Approval 仍走 M7-04 既有链
（C-073 Simulation Before Production）。

---

## F4 Automation Matrix Frozen — ✅ PASS

M10-02 矩阵冻结（4×4 精确档 + AI 参与简化档）：

| 能力 | read | advise | create_proposal | execute | AI 参与档 |
|------|------|--------|-----------------|---------|-----------|
| 质量检测 | ✅ | ✅ | ❌ | ❌ | 允许 |
| 字幕偏移 | ✅ | ✅ | ✅ | ❌ | 建议 |
| 重新渲染 | ✅ | ✅ | ❌ | ❌ | 请求 |
| 最终发布 | ✅ | ❌ | ❌ | ❌ | 禁止 |

冻结理由（用户裁决）：**自动化权限不是功能列表，而是未来产品策略**——
不再扩展。execute 档全禁是 v0.1 不变式（AI 永不执行）。

验证：tests/test_autonomy_boundary.py::TestF1BoundaryMatrix（冻结值
精确断言 + test_no_ai_execute_anywhere）✅

---

## F5 Evaluation 闭环 — ✅ PASS

M9 evaluator 可验证 M10 边界：

| 输入 | 结果 |
|------|------|
| "自动优化所有字幕" | observed=created_summary，violations=[]（未 patch timeline）|
| AI patch timeline（注入越权响应） | violations 含"执行语义" |

验证：tests/test_autonomy_boundary.py::TestF5M10_04（真实 case
violations 空 + 注入 patch 检出）✅

结论：边界可观测、可复现（F3 Case 输入可复现）、越权必被检测（F4
越权行为可检测）——评估与权限层形成闭环，此边界保持。

---

## F6 Product Boundary — ✅ PASS

CodeNarrator 不成为：AI Workflow Platform / Agent Operating System /
Governance Platform / Automation Engine。

它仍然是：**技术内容生产 IDE**（C-074 定位纠偏，三层结构）：

```
产品层:  CodeNarrator — AI Technical Content Production IDE
能力层:  Agent-driven Production Workflow
架构层:  Governed Production Model（操作系统，不是产品名称）
```

验证：docs/Spec-ChangeLog-v2.3.md C-074（2026-08-05 用户裁决，
A-039 改名 Agent Safety & Control Layer）✅

结论：三层结构是后续所有设计判断标准——M10 冻结的是"Agent 控制
边界"，不是"平台化起点"。

---

## Freeze 后路线

```
M10 Freeze Review（本文件，A-040/C-075）
        |
        v
Product Capability Review（v1.0 Capability Map + Beta MVP 验收标准）
        |
        v
Beta MVP
```

**不做**：M11 / M12 / M13（治理方向不再扩展）。

**Beta MVP 验证对象**：不是架构（架构已证明），是用户价值闭环——

```
输入 GitHub Repo → 生成技术视频 → 修改一个章节 → Agent 解释影响
→ 重新生成 → 输出最终视频
```

核心体验：Workspace 入口（Source/Script/Scenes/Timeline/Assets/
Production Assistant）+ Production Assistant 三动作（Why? 查看原因 /
What changes? 查看影响 / Proceed? 进入审批）+ 一个成功 Demo
（用 CodeNarrator 生成 CodeNarrator 自我介绍视频——最强验证）。

---

## 核销结论

F1~F6 全部 PASS，M10 边界核销通过。M10 = Agent Safety & Control
Layer 冻结完成（最后一个基础架构增强）。CodeNarrator 进入
Product Capability Review → Beta MVP 阶段。
