# ADR-001: Artifact Version & Render Semantics

- 状态：Review Approved（用户裁决 2026-08-06；补充 Decision Detail 后 Accepted）
- 关联：Run #002/#005 发现（final v2 引用 render v1——final artifact != latest render）
- 类型：架构决策记录（ADR——先定义语义，不直接实施）

## 背景

Run #002 与 #005 均观察到：

```
script v2
    ↓
audio v3 / v2
    ↓
timeline v2
    ↓
render v1（未重跑）
    ↓
final v2（引用 render v1）
```

系统允许 `final artifact != latest render`。GUI 显示"章节渲染 · 需重做"与
"出片 · 已完成 v2"并存——用户无法判断 v2 视频的内容一致性。

这不是 bug，而是**版本语义未定义**。若版本语义不冻结，后续 Timeline Patch、
Render Cache、Resume、Export Runtime 都会出现漂移。

## 问题域

```
Narrative Version
        |
        +-- Timeline
        +-- Script
        +-- Audio
        +-- Render Output
```

必须裁决：这些 Artifact 之间的版本关系、身份与回滚语义。

---

## Decision 1: Version Source of Truth

### 裁决（Review 补充 2026-08-06）

**Timeline IR = 唯一 Source of Truth。**

不是 Timeline + Script。关系：

```
Timeline IR Version
        |
        +---- Script Projection
        +---- Audio Generation
        +---- Render Output
```

Script 本质是 Timeline 的一种表达（Projection）：

```
Timeline: { segment: "n_008", text, translation, speaker, timing }
Projection: script.md / script.txt / voice script
```

若 Script 也是 source，未来会出现 `Timeline v2 / Script v2.1 / Audio v2`——
无法判断哪个是真相。因此：

```
Timeline IR = Source Version
Script = Narrative Projection Artifact
```

### 备选（否决）

- Timeline + Script 双 source（版本真相分裂）
- 每 artifact 独立版本（final 可引用旧 render 不被判定不一致）
- Final 自持版本（与上游解耦，失去可追溯性）

---

## Decision 2: Render Artifact Identity

### 裁决（Review 补充 2026-08-06）

Render 不直接属于 Version：

```
Version + Render Configuration + Runtime Environment = Render Artifact
```

同一 Timeline v2 可有多个 render（web / youtube / preview）——都是
`Source: Timeline v2` 的不同 Artifact。

**Render Artifact MUST record：**

```
- source_version
- render_profile
- runtime_version
- generated_at
```

否则无法解释"为什么两个 v2 视频不同"。

### 目录结构（裁决）

```
versions/
 ├── v1/
 │    ├── timeline.json
 │    ├── script/
 │    ├── audio/
 │    └── renders/
 │          ├── default/
 │          └── preview/
 ├── v2/
      ├── timeline.json
      ├── script/
      ├── audio/
      └── renders/
```

**Version 是一级概念，Render 是 Artifact 类型**——不要 renders/v1 作为根。

---

## Decision 3: Rollback Semantics

### 裁决（Review 补充 2026-08-06）

**不可变版本。Rollback = 创建新版本**（不是恢复旧版本）：

错误（历史断裂）：

```
v1 → v2 → (delete) → v1
```

正确（历史连续）：

```
v1 → v2 → v3 (source=v1, operation=rollback)
```

**Rollback Metadata：**

```
version: v3
parent: v2
rollback_target: v1
operation: rollback
```

---

## Projection Consistency Rule（Review 补充 2026-08-06）

任何派生 Artifact 必须声明 `source_version`：

```
audio_v2  → source: timeline_v2
render_v2 → source: timeline_v2
```

若 `timeline_v3 / audio_v2`——状态是 **stale**，不是错误：

```
valid but outdated projection
```

允许，但必须显式标记（与 C-085 truthfulness discipline 一致：
UI 不得展示超过事实的数据）。

---

## 影响面（版本语义冻结后受益）

- Timeline Patch（M5 Correction）：patch 后 timeline 版本如何表达
- Render Cache：按版本缓存 render（v1/v2 独立）
- Resume：从 checkpoint 恢复时版本一致性
- Export Runtime：导出锁定版本语义

## 裁决汇总（2026-08-06 Review）

| 项 | 裁决 |
|----|------|
| Source of Truth | Timeline IR（唯一） |
| Script | Projection（Narrative Projection Artifact） |
| Render | Derived Artifact（Version + Config + Runtime） |
| Version | Immutable（一级概念，versions/vN/） |
| Rollback | Create new version（v3 = rollback to v1，带元数据） |
| Stale | 允许，但必须显式标记（valid but outdated projection） |

## 待裁决点（已裁决 2026-08-06）

1. ~~Source Version 载体~~ → Timeline IR 唯一
2. ~~Render 目录结构~~ → versions/vN/{timeline, script, audio, renders/}
3. ~~Rollback UI 表达~~ → "Create new version from previous state"（Rollback
   v2 → v1 = Created v3，source=v1；不使用"恢复版本"——避免覆盖理解）
4. ~~与 C-085 衔接~~ → Projection Consistency Rule（source_version 声明 +
   stale 显式标记）

## 实施边界

ADR-001 只定义语义，不规定代码结构。批准后进入 **C-087 Version
Implementation Contract**——不重新设计版本系统，只把 ADR-001 翻译成
实现验收条件。
