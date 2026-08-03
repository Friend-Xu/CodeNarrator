# M2 Quality Layer Specification

> M2 Architecture Review 文档 2/4 | 2026-08-03 | 状态：草案待审
> 核心裁决：**Quality = observation，不是 authority。QualitySnapshot 是 Runtime Entity，不是 Artifact。**

---

## 1. 现状

- Runtime-State 5.5 已定义 QualitySnapshot（spec-ready：snapshot_id / policy / checked_at / issues；快照不可变仅追加；QualityIssue 无生命周期；不进 Artifact version）——**Implementation Deferred（M1-Freeze-Audit G-04）**
- C-020 Quality Vocabulary：constraint_check（确定性）/ fact_verification（独立能力，M1 不虚假自动化）/ human_approval（最终裁决）
- 代码：validator（services/revision.py）已产 constraint_check 结果（entity/numeric/length/style/source_constraint）——**M1 已有 Quality 数据，缺的是观察层**

## 2. 定位裁决

### QualitySnapshot = Runtime Entity（belongs_to artifact_version）

```json
{
  "snapshot_id": "qs_001",
  "belongs_to": { "artifact_id": "script", "artifact_version": 3 },
  "policy": "revision",
  "checked_at": "2026-08-03T11:00:00Z",
  "checks": [
    { "type": "entity_integrity", "result": "pass" },
    { "type": "numeric_integrity", "result": "pass" },
    { "type": "constraint_check", "result": "checked" }
  ],
  "warnings": []
}
```

- **不是 Artifact**：用户不编辑它、不产生版本、不进入 stale 传播
- **不属于 script 内容**：不污染 Artifact（"这个版本怎么样" ≠ "这个版本是什么"）
- **belongs_to {artifact_id, artifact_version}**：绑定具体不可变版本；字段名对齐 M1 契约（与 generated_from 的 {artifact, version} 区分）
- **不预留 scope 字段**（M2 裁决）：未来 step 级质量若出现（三种方案未定），按真实需求扩展，不为假设需求冻结数据模型（YAGNI）

### 生命周期

```
ArtifactCreated（script v3）
    ↓
QualityEvaluation（检查器运行）
    ↓
QualitySnapshot（记录，追加归档 quality/archive/）
```

### 谁产生 / 谁消费

| 角色 | 内容 |
|------|------|
| 产生 | Quality Evaluator（M2 最小 = 确定性检查器：复用 revision.py validator 的 constraint_check 能力；fact_verification 是独立能力，M2 不虚假自动化） |
| 消费 | UI QualitySnapshot 投影（徽章/警告）；Release Gate（M2 不实现，C-020 human_approval 才是裁决） |

## 3. 阻断性裁决（关键）

**QualitySnapshot 不参与生成门禁。**

禁止：

```
LLM → Quality → Gate → Artifact    （自动审核系统——错误方向）
```

保持（M1 已冻结）：

```
LLM → Candidate → Proposal → Human Approval → Artifact
```

Quality 只观察、报告；**Human Approval 是唯一决策 authority**（C-020 三词表）。

## 4. 与 C-020 的关系

| 词 | 用途 |
|----|------|
| constraint_check | QualitySnapshot 的 checks（M2 实现，确定性） |
| fact_verification | 独立能力（M3+；不虚假自动化） |
| human_approval | Proposal accept / approve_step（M1 已有，最终裁决） |

## 5. 存储

```
workspace/<project>/quality/
├── current.json          # 最新快照视图（§6.1 已有定义）
└── archive/qs_001.json   # 不可变追加
```

（§6.1 目录契约已含 quality/——M2 落地填充）

## 6. 验收

- Case Q1：apply_revision 后 → QualitySnapshot 生成（script v+1 → 新快照）
- Case Q2：快照不可变——同一版本重复评估不覆盖（追加新 snapshot_id）
- Case Q3（负向）：Quality fail ≠ 阻断——提案仍可由 Human 接受（快照仅记录）
- Case Q4：投影——/api/state 暴露 current quality → UI 显示徽章
