# M2 Runtime Recovery Specification

> M2 Architecture Review 文档 1/4 | 2026-08-03 | 状态：草案待审
> 冻结句：**Session Recovery restores user decision context, not execution context.**

---

## 1. 现状（M1 已恢复 vs 未恢复）

| 项 | M1 状态 | 承载 |
|----|---------|------|
| Project（workspace 切换） | ✅ | project.json + open_project |
| Artifact 当前版本 | ✅ | 根指针 + versions/ |
| MaterialRequest | ✅ | session/material_requests.json |
| Pending Proposal | ✅ | session/snapshot.json（C-021） |
| Workflow 执行状态 | ❌ | — |
| Agent 中间状态 | ❌ | — |
| 未完成任务 | ❌ | — |
| UI 光标位置 | ❌ | — |

## 2. Recovery Boundary（核心裁决）

**恢复用户可感知的决策上下文，不恢复系统内部运行过程。**

### Level 1：必须恢复（用户决策未完成的事实）

| 项 | 理由 |
|----|------|
| Artifact State（script v3 / scene v2 / outline v1） | 事实源 |
| Pending User Decision（Proposal waiting_user） | 用户还没做决定 |
| Material Request（waiting_upload） | 用户任务未完成 |

> M1 已全部实现（Level 1 = M1 现状的正式化）。

### Level 2：可以恢复（M2 后半，谨慎）

| 项 | 风险 |
|----|------|
| Workflow Cursor（做到哪一步） | 引入 workflow state machine / checkpoint / resume 语义 |

先决条件：Runtime Persistence Review 的 Entity inventory 完成后再定 cursor 粒度。
M1 的 Runtime-State 5.4 已有 `runtime_cursor{stage, step}` 字段定义——M2 落在 snapshot.json。

### Level 3：不恢复（重新生成）

```
❌ LLM context（对话历史/模型上下文）
❌ Agent reasoning（推理过程）
❌ temporary cache（_candidates 等会话缓存）
❌ tool execution stack（执行栈）
```

理由：这些都是生成过程，不是决策事实；恢复它们会引入"执行恢复"而非"决策恢复"。

## 3. Snapshot 扩展（session/snapshot.json）

```json
{
  "session_id": "s_001",
  "project_id": "project_01",
  "pending_proposals": [ ... ],          // M1 已有
  "material_requests_cursor": 0,          // M2：只存位置，不存内容（内容在 material_requests.json）
  "runtime_cursor": { "stage": "script_review", "step": "n_003" }  // M2 后半（Level 2）
}
```

- pending_proposals 是唯一落盘的决策上下文内容（C-021）；cursor 只存指针
- 不落盘：LLM 缓存、候选暂存（_candidates 属 Level 3）

## 4. 恢复流程

```
Server start
    ↓
读 session/snapshot.json（存在 → 恢复；不存在 → 空会话）
    ↓
投影 pending_proposals / material_requests → /api/state
    ↓
UI rehydrate：ProposalCard / MaterialRequestCard / 待确认标记（M1 已验证此链路）
```

## 5. 验收

- Case R1：server 重启 → Pending Proposal 仍在 → accept 可完成（M1 已过，M2 回归）
- Case R2：重启 → MaterialRequest 状态保持（M1 已过）
- Case R3（M2 新增）：重启 → runtime_cursor 恢复 → UI 回到 script_review/n_003 位置（Level 2 验收）
- Case R4（负向）：重启 → LLM 上下文不恢复（无残留）——断言会话内无执行状态文件

## 6. 边界声明

- 恢复的是**决策上下文**；**执行上下文重新生成**（与"任务从任务头重跑，资产版本不丢"——C-009——一致）
- 不引入执行恢复（checkpoint/resume 状态机）到 M2；Level 2 cursor 仅投影指针
