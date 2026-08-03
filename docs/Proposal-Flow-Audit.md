# Proposal Flow Alignment Audit（P3）— 2026-08-03

> 目标：验证 Creation/Revision Proposal 是否共享同一决策模型（A-007 / C-018 冻结的
> Candidate ≠ Proposal 概念的落地检查），产出 Proposal 生命周期统一判定。
> 方法：Runtime-State 5.1/5.4 × UserWorkflow 3.3/4.4 × UI-Interaction 5.2 × 代码现状 四点核对。
> 输出：7 审计项 + G-06 + C-021 草案 + 实现分支（Step 1-4）。

---

## 审计项 1：Creation/Revision 是否共享 Runtime Proposal

**结论：✅ 模型已统一；Creation Flow 存在 Proposal Gate 缺失**

- `RevisionProposal.type` 已是 `Literal["creation", "revision"]`（models.py）——模型层未拆实体，Scene/Voice/Visual Proposal 可直接复用
- **仅 Revision Flow 实例化该实体**；Creation Flow 现状：

```
Candidate[]（3 个 dict，不落盘）
   ↓ select_outline（直写 outline.json v1）
```

绕过 Proposal 生命周期（无 proposal_id / 无状态转移 / 无会话记录）。

**准确措辞**："Runtime Proposal Entity 已支持 creation/revision 双类型；当前实现仅 Revision Flow 使用该实体，Creation Flow 存在 Proposal Gate 缺失"（不是"Outline 没有 Proposal 模型"——后者会误导成模型问题）。

规格对照：UserWorkflow 3.3 已定义"系统产生候选 → 用户选择 → 确认定稿"（M1 链路落地）——缺的是实现侧实体化，非规格缺口。

---

## 审计项 2：UI 是否正确分离

**结论：✅ 分离成立，保持 ProposalCard / ChangePreviewPanel 两个组件**

| 组件 | 认知任务 | 核心信息 |
|------|---------|---------|
| ProposalCard（Creation） | "我要不要采用这个方案？" | candidate / reason / impact |
| ChangePreviewPanel（Revision） | "这个改动要不要替换原内容？" | old / new / impact / validation |

不合并、不抽象 `ActionCard`（MaterialRequestCard 生命周期不同：用户提供外部资源 vs 批准系统生成结果——三者保持独立）。

---

## 审计项 3：select_outline 语义

**结论：✅ 冻结为 accept Creation Proposal**

```
select_outline(candidate)
    = accept Creation Proposal
    → outline artifact 创建（v1，候选不落盘，无 v2 前提）
```

- 不做"UI 状态 + 后续 Apply"（多一个状态无价值）
- 不做"直选即生成 script"（违反 Outline→Script 阶段边界）

---

## 审计项 4：Proposal 持久范围

**结论：⚠️ 需要规格澄清 C-021（语义冻结，不指定实现结构）**

- **不引入 `session/proposals.json`（Proposal Store）**——避免与 Session Snapshot 双源（"谁是真相"）
- 区分两个概念：
  - **Session Snapshot**（Runtime 5.4）：恢复状态（project / pending_tasks / pending_proposals）
  - **Proposal Store**（独立实体存储）：M1 不需要；M2+ archive 时独立定义
- C-021 措辞：Proposal 会话持久化承载位置由 Session Snapshot 管理（pending_proposals），不进入 Artifact Storage（Proposal 是 Runtime Entity 非 Artifact）；M2+ archive 独立定义

---

## 审计项 5：是否进入实现

**结论：✅ 进入 Outline Proposal 实现（Step 1-4），无额外规格变更（仅 C-021 澄清）**

---

## 审计项 6：Proposal Projection Recovery（新增，G-06）

**结论：⚠️ G-06 确认——问题在 Projection 层，不在存储层**

> **G-06：Pending Proposal exists but UI projection restoration incomplete（幽灵状态）**

- 现状：`_pending` 进程内存（server 存活则 proposal 存在）；UI 无 rehydration——刷新 → ChangePreview 关闭，服务端 proposal 成孤儿
- 目标流：Server restart → Session Snapshot restore → Proposal projection → ChangePreviewPanel reopen
- M1 处置范围：**pending_proposals 恢复投影**（G-03 的其余部分——任务恢复/光标——保持 M2）

---

## 审计项 7：Approval Side Effect Boundary（新增）

**结论：✅ 冻结——Proposal Approval 不得变成 Pipeline Trigger**

| 动作 | 允许副作用 |
|------|-----------|
| Accept Outline Proposal | 创建/更新 outline artifact |
| Accept Revision Proposal | 更新目标字段版本（script v+1） |
| Generate Script | 独立 Workflow Action |

阶段边界保持：Material → Knowledge → Outline → Script（accept outline ≠ generate script）。

---

## C-021 草案（待登记）

```
标题: Proposal Session Persistence Boundary
现状: Runtime-State 5.1 "M1 会话级存在，不落盘"；实现为进程内存 _pending；
      UI 无 rehydration（G-06）；Creation Flow 无 Proposal 实体
目标: Proposal 会话持久化承载位置由 Session Snapshot 管理
      （snapshot.pending_proposals，随快照恢复）；
      不进入 Artifact Storage（Proposal 是 Runtime Entity 非 Artifact）；
      不引入独立 Proposal Store（避免双源）；
      M2+ proposal_archive 独立定义
类型: 边界澄清 | 涉及: Runtime-State 5.1 / 5.4 / UI-Interaction 5.2 | 状态: 待登记
```

---

## 实现分支建议（审计后 Step 1-4）

```
Step 1  Proposal 生命周期接口统一
        create_proposal() / accept_proposal() / reject_proposal()（薄服务层）
Step 2  Outline 接入 Proposal
        generate_outline_candidates() → CreationProposal[]（非 dict[]）
        select_outline → accept Creation Proposal
Step 3  UI 接真实 Proposal
        ProposalCard 消费 CreationProposal（非静态 mock）
Step 4  Session Projection（G-06 处置）
        pending_proposals 落 snapshot + /api/state 投影 + GUI rehydrate
```

三不做：Outline Agent（自动生成 10 版/评分/排序）/ Candidate Ranking（→ Preference Model）/ Proposal History（M2+ archive）。

---

## 审计登记（执行后更新 2026-08-03）

- G-06：Pending Proposal exists but UI projection restoration incomplete → ✅ 已处置（Step 4：pending_proposals 落 snapshot + 投影 + GUI rehydrate；Case 4 刷新验证通过）
- C-021：Proposal Session Ownership Boundary → ✅ 已登记（Spec-ChangeLog）
- C-022：Proposal Payload Naming（candidate → payload 统一）→ ✅ 已登记（Spec-ChangeLog）+ 落回 Runtime-State 5.1 / UI-Interaction 5.1+6.4
- Step 1-4 实现完成：ProposalService（生命周期）+ 领域 Approval Handler（accept_outline_proposal / reject_proposal）+ Outline 接入 Creation Proposal + GUI ProposalCard 真实消费 + Session Projection
