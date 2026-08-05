# C-086 Beta Boundary Repair Contract

- 状态：Accepted（用户裁决 2026-08-06，允许实施）
- 关联：Run #003 HOLD（b84ec12）
- 类型：规则修订（意图边界 + 长任务可观察性）
- 目标：修复用户旅程进入修改链路与长任务可观察性的两个 P0 阻断点

> 本契约只定义"系统必须如何表现"，不规定代码结构（parser 文件、
> 状态枚举位置、UI 组件名称等）。实现可自由演进。

## Accepted 登记（用户裁决 2026-08-06）

```
C-086 Accepted

Reason:
Run #003 identified two P0 boundary failures.

Scope:
- Intent mutation routing
- Import runtime observability

Non-scope:
- LLM latency optimization
- UI redesign
- Parser implementation details

Validation:
Run #004 Boundary Repair Validation
```

---

# C-086-A Intent Boundary Contract

## 1. 背景

Run #003 发现：

用户自然语言修改请求：

> 第三章讲简单一点

被识别为：

> summary / 状态查询

导致系统返回资产状态，而不是进入修改 Proposal 流程。

该行为属于**意图方向反转**：

```
用户：我要改变内容
系统：我展示当前状态
```

该问题阻断 Agent 修改闭环。

## 2. 契约目标

系统必须优先识别用户是否表达"内容变化意图"。

当输入同时包含：
- 内容对象
- 修改动作

必须进入 Mutation Intent。

**不得因为缺少具体关键词而降级为查询类 Intent。**

## 3. Intent Priority Rule

Intent 判断优先级：

```
Mutation Intent
    > Creation / Generation Intent
    > Query Intent
    > Status Intent
```

若存在修改可能，不允许优先进入状态查询。

## 4. Mutation Verb Family

系统应维护**语义类别**，而非无限扩展关键词。

Mutation 表达包括但不限于：

| 类别 | 表达 |
|------|------|
| 内容简化 | 讲简单一点 / 讲浅一点 / 降低难度 / 不要这么技术化 |
| 内容替换 | 换个例子 / 换个说法 / 重新解释 |
| 内容调整 | 展开一点 / 压缩一点 / 删除这部分 / 调整一下 |

这些表达统一映射：

```
modify_narrative
```

## 5. 验收标准

以下输入必须进入修改链路：

**Case A**

```
第三章讲简单一点
```

Expected：

```
modify_narrative → target resolver → proposal
```

**Case B**

```
这里太技术化，换个例子
```

Expected：

```
modify_narrative → target resolver → proposal
```

禁止结果：

```
summary / asset_status / show current state
```

---

# C-086-B Import Observability Contract

## 1. 背景

Run #003 发现：

UI 显示：

```
LLM 约 10~30 秒
```

实际执行：

```
约 8 分钟
```

其中：

```
plan_axes ≈ 7.5 分钟
```

期间用户无法判断：正在执行 / 等待模型 / 卡死。

## 2. 契约目标

Import 必须具备**运行阶段可观察性**。

系统不得仅提供：

```
Loading... / Processing...
```

等无状态反馈。

## 3. Import Job 状态模型

最低状态：

```
pending → extracting → structuring → planning → building → completed
```

失败：

```
failed
```

取消：

```
cancelled
```

## 4. UI 必须展示

运行阶段：

```
当前阶段：分析章节结构
```

执行时间：

```
已运行：06:32
```

阶段信息：

```
阶段：3 / 5
```

## 5. 时间承诺规则

禁止：

```
预计 10~30 秒
```

除非该预测来自真实历史统计。

默认表达：

```
正在分析，耗时取决于内容规模和模型响应。
```

## 6. 验收标准

Import 执行超过 30 秒时，用户必须能够确认：

```
系统仍在运行
当前执行阶段
已经消耗时间
```

禁止：

```
无限转圈 / 无阶段信息 / 误认为失败
```

## 7. 状态真实性原则（审查补充 2026-08-06）

Import Job 状态必须反映**实际执行阶段**。

禁止：

- 前端固定时间推进
- 虚假百分比
- 无后端依据的进度动画

---

# C-086 完成条件

## Intent Boundary

```
自然语言修改请求 → Mutation Intent → Proposal
```

稳定进入修改链路。

## Import Observability

```
Import Job → 阶段状态 → 用户可理解进度
```

稳定反馈运行状态。

---

# 后续路线（冻结）

```
C-086 A/B 实施
        ↓
Run #004 Boundary Repair Validation
  验证范围（仅两个输入）：
    1. 第三章讲简单一点
    2. 这里太技术化，换个例子
        ↓
通过后
        ↓
Run #005 Full A→E Journey Validation
```
