# M3 Creation Decision Governance Freeze Review

> 2026-08-04 | 定位：**M3 实现完成审计（核销记录），不是新 Spec**
> 前序：docs/M3-Review-02-Decision-Framework.md（ADR Collection）、
> docs/M3-Implementation-Spec.md（Phase 1~4 实现规格）、Spec-ChangeLog C-027~C-037

---

## 1. Decision

```
STATUS: FROZEN（用户裁决 2026-08-04）
Commit Range: cf766e8（Review 冻结）→ 87d212f（Phase 4）
```

冻结判断依据：M3 Success Criteria 5 条全部核销（见 §2），治理模型从
"冻结规则"变为"可运行系统"——AI 只产候选、Human 决策、Runtime 执行。

## 2. Goal Verification — M3 Success Criteria 核销

| # | 标准 | 证据 |
|---|------|------|
| 1 | C-027~C-037 all have implementation mapping | 见 §3 映射表（每项有代码 + 测试断言） |
| 2 | All creative artifact creation paths obey Proposal Boundary | plan_scene 废弃（test_plan_scene_gone_from_module 断言）；scene/voice/visual/outline 创建全部 propose → accept |
| 3 | Scene creation and revision both use Proposal lifecycle | propose_scene/accept_scene + propose_scene_revision/apply_scene_revision（R1~R5 测试） |
| 4 | Four invariants hold | Observation/Generation 非决策（AUTHORITY 映射完整断言）；Rule rejection ≠ AI rejection（拒绝不落盘测试）；Execution 不拥有意图（confirmed 校验） |
| 5 | Voice Identity / Visual Direction human-visible creative choice | GUI 候选 Dialog（浏览器实测 4 风格候选 + 采用）；voice 3 候选 persona |

验证链：339 tests 全过 / verify 模板全链 8 段 + [4.5][4.6] 创作决策段 /
浏览器验收（Phase 2 Dialog、Phase 3 History、Phase 4 拦截 403）。

## 3. Delivered Commits（实现映射核销）

| 提交 | 阶段 | 冻结项落地 |
|------|------|-----------|
| `ec0890c` | Phase 1 Scene Governance + Correction | C-027（scene 创建治理）、C-031（scene 行）、C-032（R1~R5）、C-033（ownership 不变断言）、C-037 伴生（HUMAN_ONLY 标注） |
| `d787054` | Phase 2 Voice/Visual Proposal | C-031（voice/visual 行）、C-030（decision_origin=human 进提案）、C-036（visual 锚点 RC-2） |
| `236d8f8` | Phase 3 Batch Review + Provenance | C-029（三区域投影）、C-034（字段规范化 + review_queue）、C-035（decision_log.jsonl + 双向完整性） |
| `87d212f` | Phase 4 Authority Enforcement | C-037 §6（AUTHORITY 全量映射 + confirmed 校验） |

C-028（Closed）落地：narration 初稿直写保留 + A-007 修订流（已验证修订路径
存在 → 初稿 System Applied 语义成立，矩阵行不变）。

## 4. Boundary Verification

### Single Source of Truth — PASS

- Proposal 是唯一决策容器（无 Batch/Review 实体——C-034 投影）
- Review Queue / Decision History 是派生投影（server.py 只读派生）
- decision_log.jsonl 是 ledger 非第二事实源（append-only，不参与恢复）

证据：test_decision_log.py（append-only / reject 不记录）、test_review_queue_projection_shape

### Human Authority — PASS

- human 工具执行拦截：无 confirmed → 403（test_human_tool_requires_confirmed）
- decision_origin=human 记录（log 条目 origin 断言）
- Quality 不阻断（C-020 保持，M2 红线未破坏）

证据：test_authority_mapping_complete（31 工具全映射）、API 冒烟 403

### Dependency Direction — PASS

- Visual 依赖 confirmed Scene（propose_visual_direction 锚点校验）
- 无 Proposal→Proposal 依赖（consumes 语义，未引入 DAG/blocked）

证据：test_visual_propose_requires_confirmed_scene

### Media Boundary（M2 保持）— PASS

- scene 修订 generated_from 保持 script（语义来源不变，决策经 proposal_id 回溯）
- 339 tests 无回归（M2 全链仍过）

## 5. Explicit Non-Goals（M3 明确未做）

- scene auto-apply（仍 Unit Human Review——矩阵行未动，C-033 Rule 5）
- ownership 改变（降级只走设计期重新裁决）
- 新修订模型（复用 RevisionProposal/Candidate/Target）
- generic agent execution（无 Agent 自主规划）
- caller context 身份层（YAGNI——防线 = UI 确认流 + confirmed 校验 + MCP 客户端权限）
- Batch 原子事务（N 次 apply，无 rollback）
- decision_log 覆盖 system_default 初稿类生成（无提案的生成溯源——M4 候选）
- Voice Expression 的 TTS 情绪真实渲染（Expression 决策已落地，渲染属 Execution）
- Visual Artifact Generation（风格方向已决策，图片/SVG 渲染属 M4 Render Pipeline）

## 6. Transition to M4

M3 完成后 Runtime 治理闭环。M4 议题（候选，待用户裁决）：

1. **Render Pipeline**：visual_direction/voice_identity 决策 → 真实渲染执行
   （M4 是"决策消费"阶段——M3 的决策产物需要渲染落地）
2. **Scene 降级重新评估**：Correction Path 已存在（Phase 1）——按 C-032
   设计期裁决流程重新评估 scene 是否从 Human Review 降级
3. **decision_log 覆盖初稿类**：system_default 生成溯源补齐
4. **Timeline（M4 预留）**：final 资产 manifest → 时间组合

---

*本文档是 M3 冻结锚点：全部内容来自已冻结裁决 + 实现证据核销；M4 决策
经 Spec-ChangeLog 登记（C-038 起）。*
