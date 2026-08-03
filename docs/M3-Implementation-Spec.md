# M3 Implementation Specification

> 2026-08-04 | 定位：**Implementation Spec（how to build）**——不是 ADR、不是 Review
> 来源：M3 Review-01~04 全部裁决（C-027~C-037 冻结）+ 用户路线裁决（2026-08-04）
> 文档分层：ARCHITECTURE=implemented facts / ADR=frozen decisions /
> Implementation Spec=how to build / Review=why decided

---

## 1. Scope

```
Phase 1  Scene Proposal Governance + Correction Foundation（本阶段）
Phase 2  Voice / Visual Proposal
Phase 3  Batch Review Consumption（C-034/C-035/Review Queue）
Phase 4  Authority Enforcement（C-037 MCP permission boundary）
```

每阶段完成后经 M3 Freeze Review 核销（实现完成审计，非冻结文档正确性审计）。

## 2. Frozen Decisions（实现不得偏离）

- **C-022 RevisionTarget 复用**：scene 修订定位用 `{artifact_id: "scene", step_id, field}`——不新造定位模型
- **C-033 ownership invariant**：补能力 ≠ 改变默认权——scene 完成 Phase 1 后仍是 Unit Human Review（矩阵行不变）；降级是设计期重新裁决
- **Proposal Governance invariant**：所有 Scene mutation（创建/修订）必须经过 Proposal boundary——禁止创建直写 + 修订走 Proposal 的分裂路径（C-027）
- **C-037 四句 invariant**：Observation does not mutate. Analysis does not decide. Generation does not approve. Execution does not own intent.

## 3. Phase 1 — Scene Proposal Governance + Correction Foundation

### 3.1 Scene Creation Governance（治理入口落地）

旧：

```
outline confirmed → plan_scene() → scene artifact（直写——C-027 违规）
```

新：

```
outline confirmed → scene candidate → Scene Proposal → Human review → scene artifact v1
```

- `propose_scene(step_id)`：生成 scene 候选（LLM/模板）→ ProposalService（type=creation, target={artifact_id:"scene", step_id}）→ need_user_confirm
- `accept_scene(proposal_id)`：Human accept → scene 资产创建（generated_from script 版本 + proposal_id）
- **旧 `plan_scene` 废弃**（越权测试：直接写 scene 的路径必须不存在）

### 3.2 RevisionTarget（R1 Targetable，复用 C-022）

```
{ "artifact_id": "scene", "step_id": "n_001", "field": "scene_type" | "body" }
```

### 3.3 Candidate Provider（R2 Candidate）

- RevisionCandidateGenerator 增加 scene provider（scene_type / body）
- 复用 A-007 防御改写（llm_text）+ 确定性校验
- **单候选 + old/new 对照**（C-032 R2：不要求多候选）

### 3.4 Scene Revision Handler（R3 Two-phase + Apply Router）

- 独立领域 handler（services/scene_revision.py）——**不改 script.py 泛化**
- Apply Router 分发：script_revision_handler / scene_revision_handler
- **禁止** `if type == "script": ... elif type == "scene": ...` 分支链

### 3.5 Validation（R4 Propagation + R5 Reviewable）

- R4：scene v+1 → preview stale（单跳，现有 generated_from 机制）；不级联
- R5：scene diff（scene_type / body 结构对比，Decision Primitive）

### Phase 1 验收标准（冻结）

```
创建：generate_scene_candidate → create_scene_proposal → approve → scene artifact
      assert artifact.generated_from.proposal_id
修改：revise_scene → proposal → apply
      assert old_scene.version + 1 == new_scene.version
越权：plan_scene() 不能直接写 scene.json（必须失败或转换为 Proposal）
Correction Contract 五条（R1~R5）每条可断言
ownership 不变：scene 仍 Unit Human Review（矩阵行不动）
```

## 4. Authority Companion（Phase 1 伴生，非完整权限系统）

- 工具元数据 `authority_required="human"`：apply_revision / apply_finalize / approve_step / select_outline / reject_proposal / accept_scene / apply_scene_revision
- server.py 校验范围：human-only 工具经 UI 确认流（HTTP）+ MCP 权限系统（直连）——不引入 caller context 身份层（YAGNI）
- Phase 4 才做：MCP permission model / role-based authority / external agent policy

## 5. Phase 2 — Voice / Visual Proposal（预告）

- Voice Identity（Project 默认 + decision_origin 记录）+ Voice Expression（Unit 覆盖）
- Visual Direction（依赖 confirmed Scene——C-036 锚点）
- M3 Demo Moment：用户可感知的创作选择（"AI 提议 + 我选择"）

## 6. Phase 3 — Batch Review Consumption（预告）

- Review Queue 投影（C-034：三区域 Required / Suggested / History）
- decision_log.jsonl（C-035）
- UI 三区域 + Proposal Card = Human Decision Interface

## 7. Phase 4 — MCP Authority（预告）

- authority_required 元数据全量落地 + MCP permission model

## 8. Non-goals（M3 明确不做）

- scene auto-apply（scene 保持 Human Review）
- ownership 改变（矩阵行不变，降级走设计期裁决）
- 新修订模型（复用 RevisionProposal / RevisionCandidate / RevisionTarget）
- generic agent execution（无 Agent 自主规划）
- caller context 身份层（Phase 1 不引入）

---

## M3 Success Criteria（冻结）

```
1. C-027~C-037 all have implementation mapping（每个冻结项有代码 + 测试断言）
2. All creative artifact creation paths obey Proposal Boundary
3. Scene creation and revision both use Proposal lifecycle
4. Four invariants hold（Observation does not mutate / Analysis does not
   decide / Generation does not approve / Execution does not own intent）
5. Voice Identity and Visual Direction Proposal provide human-visible
   creative choice（M3 Demo Moment = 治理证明 + 价值证明）
```
