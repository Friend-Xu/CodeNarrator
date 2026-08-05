# C-084 Modification Resolver Compatibility Patch

- 冻结日期：2026-08-05
- 类型：规则修订（resolver 输入兼容）
- 来源：Demo Run #002 P0 #1（中文数字"第X章"解析失败）
- 状态：已裁决，进入实施

## 定位

Run #002 判定：C-083 Modification Loop 主体成立（Intent → modification_request →
Target Resolver → Change Proposal → Impact → Approval → Artifact Version →
Regeneration 全链闭环）。P0 #1 属于：

```
自然语言覆盖率
        ↓
Target Resolver robustness
```

**不是架构问题，不需要重新设计。**

C-084 目标：

> 让中文自然表达能够稳定进入已有 Modification Loop。

## Scope（冻结）

### Allowed

#### 1. 中文数字章节解析

支持：

```
第三章        → ch_03
第十章        → ch_10
第二十三章    → ch_23
第十一章      → ch_11
```

映射：

```
三 → 3
十 → 10
二十三 → 23
```

最低覆盖：一~九十九（含 10/11/20/21…99 形态）。

实现约束：
- 纯确定性映射（无第三方 NLP、无 LLM）
- 复用现有 `_tokens` 的 `第\s*(\d+)\s*章` 路径，扩展中文数字分支

#### 2. 错误提示修正

当前提示（与解析能力矛盾，引导用户进入失败路径）：

> 请指定章节/场景（如包含关键词或"第X章"）

改为（示例改用解析器实际支持的形式）：

```
请指定修改范围，例如：
- 第 3 章
- Scene 12
- "Agent Boundary"
```

#### 3. Resolver 测试补齐

| 输入 | 预期 |
|------|------|
| 把第三章讲浅一点 | ch_03 |
| 把第十章缩短一点 | ch_10 |
| 第23章重新解释 | ch_23 |
| 把 Agent Boundary 讲浅一点 | keyword path 保持（既有行为不变） |

### 明确不进入 C-084

| 项 | 去向 |
|----|------|
| #5 "第3章"改整章还是 scene（语义策略，非 bug；Proposal 已展示 Target/Impact，用户可拒绝） | Post-Beta Backlog |
| #4 render stale（暴露 Artifact dependency graph 深层问题：final artifact != latest render） | P1 Product Polish / Dependency Consistency，后续单独 ADR |

### 禁止触碰

- Modification 架构
- Proposal 模型
- Impact / Approval
- Render dependency
- Chapter semantics

## 验收

1. `pytest tests/` 全量通过（含新增 resolver 用例）
2. 定点验证（GUI）："把第三章讲浅一点" → 解析到 ch_03 → Change Proposal → 批准 → 闭环成立（不重跑完整 23 分钟）
3. 既有 keyword path（英文关键词）行为不变

## 实施顺序

1. resolver patch（中文数字映射 + 提示修正）
2. 单元测试补齐
3. 定点验证
4. Demo Run #002 addendum（追加 P0 修复后结果）
5. 再裁决 Beta Candidate
