# ADR-001: Artifact Version & Render Semantics

- 状态：Draft（用户裁决 2026-08-06 立项，进入设计阶段）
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

### 推荐

**Timeline / Script Version = Source Version**

修改发生在：

```
Narrative Intent → Timeline / Script
```

而：

```
Audio / Video = 派生物
```

因此：

```
v2 Timeline
    +--> v2 Audio
    +--> v2 Final Render
```

### 备选

- 每个 artifact 独立版本号（现状——导致 final 可以引用旧 render 而不被
  系统判定为不一致）
- Final 自持版本（final vN 与上游解耦——失去可追溯性）

---

## Decision 2: Render Artifact Identity

### 推荐

Render 不是版本本身，它是：

```
Version + Render Configuration + Runtime = Artifact
```

身份采用：

```
renders/
 ├── v1/
 │    └── final.mp4
 └── v2/
      └── final.mp4
```

（或 render_v1.mp4 / render_v2.mp4 命名）

不使用无版本裸名（final.mp4 会被覆盖，无法审计）。

### 现状

`renders/final/` 目录 + video.mock 产物——无版本化目录（审计缺口）。

---

## Decision 3: Rollback Semantics

### 推荐

**不可变版本。** 回滚 = 新版本：

```
v1
 |
v2
 |
v3（rollback to v1 内容）
```

不允许 `v2 delete`（生产系统需要审计：为什么现在是这个版本 / 谁改的 /
什么时候改的）。

### 现状

script.json 已有文件级版本化（script.versions/v{n}.json 快照，C-083 落盘
模式）——rollback 语义应与其一致。

---

## 影响面（版本语义冻结后受益）

- Timeline Patch（M5 Correction）：patch 后 timeline 版本如何表达
- Render Cache：按版本缓存 render（v1/v2 独立）
- Resume：从 checkpoint 恢复时版本一致性
- Export Runtime：导出锁定版本语义

## 待裁决点（Review 阶段）

1. Source Version 的具体载体（timeline vs script 二选一或组合）
2. Render Identity 目录结构（vN/ 目录 vs 文件名后缀）
3. Rollback 的 UI 表达（v3 = rollback to v1 如何展示给用户）
4. 与 C-085（Status Truthfulness）的衔接：render stale 状态投影如何
   随版本语义变化

## 实施边界

ADR-001 只定义语义，不规定代码结构。批准后进入实现契约（C-087 候选）。
