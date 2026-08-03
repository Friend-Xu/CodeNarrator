# M3 Review-02 — Creation Decision Governance Framework

> 2026-08-03 | 定位：**Architecture Decision Record Collection（ADR 集合），不是 Spec**
> 职责：记录 C-027~C-035 与 Review-02.4 如何**共同运行**；ChangeLog 只承载
> 单点登记的「为什么变」，本文档承载「规则如何协作」。
> 全部内容来自已冻结裁决（用户 2026-08-03），本文档不引入新设计。

---

## 1. Purpose

M3 的核心裁决：**把 AI 从"作者"降级为"创作助手"**。M1/M2 已建立
`AI produces Proposal → Human owns Decision → Artifact records Decision`。
Review-02 把这条原则推广为可运行的治理框架——回答三个问题：

1. 什么 AI 输出必须进入 Proposal 层？（C-027）
2. 每个生成点的默认决策权属于谁？（C-031）
3. 什么时候可以降低前置确认、什么时候必须打断用户？（C-032/C-033/C-034）

## 2. Decision Model

```
Creation Decision Governance

        C-027 Proposal Boundary Rule（什么进入决策体系）
                    │
                    ▼
        C-031 Decision Matrix（默认谁拥有决策）
                    │
                    ▼
   ┌────────────────────────────┐
   │ Runtime 判定               │
   │  C-032 Correction Contract │
   │  C-033 Risk Separation     │
   └────────────────────────────┘
                    │
                    ▼
   ┌────────────────────────────┐
   │ Consumption                │
   │  C-034 Batch Projection    │
   │  C-035 Decision Provenance │
   │  Review-02.4 UI Model      │
   └────────────────────────────┘
```

**Proposal 统一容器**（唯一决策容器，C-021/C-034）：

```
decision_origin:  human | system_default | rule    （C-030）
significance:     high | medium | low               （C-033，描述变化大小）
execution_policy: require_review | auto_apply | history_only （C-034，流程状态）
status:           proposed | accepted | rejected    （已有）
```

Execution Only 的生成（媒体生产）不产生 Proposal、无决策记录。

## 3. Proposal Boundary — C-027

```
An AI output must enter the Proposal layer iff:
A) it changes Storyboard creative semantics
   (content choice / expression / visual direction /
    voice identity / structure organization)
AND B) Human can reasonably hold a preference
   before materialization (A/B options exist).

Excluded: format conversion, encoding, timing computation,
subtitle segmentation, file generation, render execution.
```

Visual 拆两层：Visual Direction Proposal（创作决策）vs Visual Artifact
Generation（生产）。Voice 拆三层：Identity（决策）/ Expression（决策）/
Rendering（生产）。

## 4. Decision Matrix — C-031（M3 Design Baseline）

| Dimension          | Decision Level  | Default           | Override              | Recovery            |
|--------------------|-----------------|-------------------|-----------------------|---------------------|
| Outline            | Project         | Human selection   | Structure change      | Proposal            |
| Narration Initial  | Unit            | System default    | User revision         | A-007               |
| Narration Revision | Element         | Human Proposal    | Intent change         | A-007               |
| Scene              | Unit            | Human Batch Review| Scene change          | Scene Revision（M3） |
| Visual Direction   | Project + Unit  | System default    | Style deviation       | Visual Proposal     |
| Visual Generation  | Execution       | System            | N/A                   | Regenerate          |
| Voice Identity     | Project         | System default    | Brand/persona change  | Voice Proposal      |
| Voice Expression   | Unit            | System default    | Emotion override      | Voice Override      |
| Voice Rendering    | Execution       | System            | N/A                   | Regenerate          |

冻结句：

- **C-028（Closed）**：`Initial generation may bypass Proposal when a
  validated correction path exists.`（narration 初稿 = 第一个 System Applied 案例）
- **Scene**：`Scene is Unit-level decision until Scene Revision Capability
  exists.`（不提前承诺异常化——scene 影响链 scene→visual→asset→render→final
  长于 narration）

三因素（Creative Ownership / Irreversibility / Correction Capability）是
**设计期政策**（决定矩阵行默认权），不参与运行时计算（C-033）。

## 5. Correction Capability Contract — C-032

```
A generation point may bypass upfront Human Review only when:
1. The decision is eligible for System Applied under Decision Matrix;
2. A Correction Path Exists.

Correction Path Exists requires:
R1 Targetable — 可精确定位（artifact + 定位键 + 字段）
R2 Candidate  — 用户意图驱动的候选变更；单候选 + old/new 对照即可，
               不要求多候选（Correction Candidate 是修复已存在决策，
               非探索方向——探索属创作 Proposal 的 A/B 候选）
R3 Two-phase  — 遵循 Proposal → Apply 生命周期（C-021）
R4 Propagation— 依赖失效与重生成计划保持正确（单跳语义）
R5 Reviewable — 应用前用户能理解变更影响（文本/结构/参数 diff，
               不一定是视觉 preview）

Missing any requirement keeps the generation point under
Human Review Required.
```

**定位**：Correction Path Exists 是 System Applied 的**必要条件，不是充分
条件**——完整判定三层：C-027（什么进入决策体系）→ Decision Matrix（默认
谁拥有决策）→ Correction Contract（何时可降低前置确认）。合同不反向吞掉
Human Authority。

## 6. Risk Separation — C-033

```
Decision Risk v1 = Static Decision Policy + Dynamic Change Significance

静态（设计期，矩阵冻结时定）:
  三因素 → 每行 Default Source（human / system_default / execution）

动态（运行期，实例级）:
  Change Significance —— 确定性结构 diff
  classify_change(old, new) -> "high" | "medium" | "low"

输入仅限: artifact fields / proposal payload / dependency metadata
禁止: prompt / LLM explanation / confidence / quality score / ranking
```

升级规则（System Applied 默认下）：

```
low    → apply silently + record（decision_origin=system_default）
medium → apply + reviewable notification（批量浏览）
high   → suspend + User Review Required
```

铁律：**Decision ownership 不可由 Change Significance 改变**——diff 大不能
创造 Proposal，diff 小不能降级 Human Review；默认所有权只由 Decision
Matrix 决定（运行时 diff 不得反向修改设计期权责）。

## 7. Batch Projection — C-034

```
Batch Review is a projection, not a Runtime Entity.
Proposal remains the only decision container.

Review Queue:
- derives from Proposal state（proposed + execution_policy）
- has no lifecycle / no persistence authority

Batch operation:
- executes multiple Proposal applies（N 次 apply()）
- does not introduce atomic batch transaction
  （100 个 Unit 第 37 失败 → 1-36 accepted / 37 pending / 38+ 可用）
```

Runtime Event 分级：

| 情况 | Event |
|------|-------|
| high + require_review | ReviewRequested（阻塞，必须处理） |
| medium | ReviewSuggested（非阻塞，批量浏览） |
| low + auto_apply | 无事件 |

## 8. Provenance Boundary — C-035

```
Artifact Provenance Boundary:
1. Artifact does not store decision_origin, significance, or review metadata.
   （C-010 外壳保持零字段；generated_from 只承担来源回溯）
2. generated_from.proposal_id 可选——有 Proposal 的决策经其回溯；
   无 Proposal 的生成（system_default 初稿类）不制造虚 Proposal，
   以 artifact+version 定位 decision_log
3. Provenance 经派生查询层解析：
   decision_service.get_origin(artifact_id, version)
   ——不提供 store.read_with_origin()（该 API 暗示 origin 是资产字段）
4. MCP/UI 需要决策上下文时必须显式查询 provenance service
5. Provenance lookup failure must not affect artifact validity

存储: session/decision_log.jsonl（append-only provenance ledger）
条目: {id, proposal?: proposal_id, artifact?, version?,
       origin: human|system_default|rule, action, ts}
定位: 不参与恢复状态 / 不作为 Artifact Source / 不产生第二事实源

Provenance Referential Integrity（双向，逻辑约束非 DB FK，测试断言）:
- 每条 artifact.generated_from.proposal_id 在 decision_log 恰有一条
- 每条已应用决策记录可定位其产物 artifact version
```

## 9. UI Consumption Model — Review-02.4

冻结四条 + 一条身份定义：

1. **可见性**：`UI never decides visibility. UI only renders decision
   projection.`——UI 消费 execution_policy，不自行判断（防第二套权威系统）。
2. **三区域**（不混成一个列表）：
   - Required Review（execution_policy=require_review → 打断）
   - Suggested Review（significance=medium → 通知徽章）
   - Decision History（System Applied 记录 → 可查可收回）
3. **Diff 粒度**：`Diff follows Decision Primitive, not Artifact Primitive.`

   | 类型 | Diff 原语 |
   |------|-----------|
   | Outline | structure tree diff |
   | Narration | semantic text diff |
   | Scene | scene intent diff |
   | Visual Direction | style/element diff |
   | Voice | identity/expression diff |
   | Render | 不进入 Proposal |

4. **Preview 归属**：`Proposal Payload = decision information；UI Preview =
   presentation generation`——候选差异信息进 payload（跨会话可恢复），
   预览渲染是 UI 层按需生成（短生命周期不污染长生命周期 Runtime Entity）。
5. **Proposal Card 身份**：Card 是 **Human Decision Interface**，不是 AI
   输出卡。展示：Target（unit + dimension）/ Origin（decision_origin）/
   Change（significance + diff）/ Action（Accept / Reject / Modify）。
   Modify 进入修订流（C-032 R1~R5）。

## 10. Non-goals（Review-02 明确不做）

- UI 自主判断显隐（禁止——可见性由 execution_policy 冻结）
- Batch Review Entity / BatchApprovalTransaction（禁止——N 次 apply）
- store.read_with_origin()（禁止——origin 不是资产字段）
- AI confidence / score / ranking 参与任何运行时判定（禁止——C-020/C-033）
- Preview 二进制进 Proposal payload（禁止——生命周期不匹配）
- 多候选进入 Correction Candidate（禁止——Correction 是修复非探索；
  多候选只属于创作 Proposal 的 A/B 选项，C-027 条件 B）
- Decision Log 参与恢复状态 / 作为 Artifact Source（禁止——C-035）

---

*本文档是 ADR Collection：每条规则对应 ChangeLog 登记（C-027~C-035），
全部经用户裁决冻结；M3 实现时经 Spec-ChangeLog 落回对应文档。*
