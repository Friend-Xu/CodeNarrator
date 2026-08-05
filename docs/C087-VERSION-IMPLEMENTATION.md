# C-087 Version Implementation Contract

- 状态：Accepted（用户裁决 2026-08-06，批准实施）
- 关联：ADR-001 Accepted（ea77bca，Version Semantics Baseline 冻结）
- 类型：实现验收契约（**翻译 ADR-001，不重新设计版本系统**）
- 目标：把 ADR-001 的版本语义落为可验证的系统行为

> 范围限制（用户冻结）：只回答 Storage / Runtime / Validation 三块。
> 不加入：新版本模型 / 新 Patch 系统 / 新 Runtime 架构 / 新 UI 交互模型。

## 审查补充（2026-08-06，Accepted 时落回）

### Version Boundary Rule（P1）

任何影响 Narrative Meaning 的修改，必须产生新的 Timeline Version。

**Script Projection 不能单独生成版本。**

禁止出现：

```
timeline_v2 / script_v3 / audio_v2
```

（重新产生 ADR-001 想消灭的版本真相分裂。）

### S1 补充：artifact_version 与 source_version 严格区分

Artifact 同时声明两者：

```json
{
  "artifact_version": "audio_v2",
  "source_version": "timeline_v2"
}
```

避免未来 `audio version != timeline version` 时产生误解。

---

## 现状与 ADR 语义的差异（翻译前必须承认）

当前数据流：

```
planning/script.json（narration 主文件，C-083 修改此文件）
    ↓
scene_plan → audio → timeline（timeline 从 audio/scene 派生）
```

ADR-001 语义：

```
Timeline IR vN = 唯一 Source Version
    +── Script Projection
    +── Audio Artifact
    +── Render Artifact
```

**翻译原则**：timeline artifact 成为版本真相载体；script/audio/render
成为声明 source_version 的派生 Artifact。script.json 保留为文件（Projection），
但其版本不再独立构成真相。

---

## Storage（验收条件）

### S1 Version Metadata

versions/vN/ 目录（Version 一级概念）内，version metadata 必须包含：

```
{ version, parent, generated_at, operation?: "rollback", rollback_target?: vN }
```

- 正常修改：operation 缺省（或 "modify"）
- 回滚：operation="rollback" + rollback_target=旧版本

### S2 source_version 声明

所有派生 Artifact（script / audio / render）必须声明：

```
source_version: timeline_vN
```

### S3 Stale 表达

派生 Artifact 的 source_version < 当前 timeline 版本 → 状态为
**stale**（valid but outdated projection）——显式标记，不伪装最新。

## Runtime（验收条件）

### R1 Export 版本选择

Export / Final Composition 必须记录它基于哪个 timeline 版本
（现有 final_artifact generated_from 语义对齐 source_version）。

### R2 Render 记录 profile/runtime

Render Artifact 必须记录：

```
source_version / render_profile / runtime_version / generated_at
```

（同一 timeline 版本可产多 render：web / preview / youtube——互不覆盖。）

## Validation（验收条件）

### V1 source_version 一致性检测

派生 Artifact 声明与 timeline 当前版本不匹配 → 投影状态 stale
（C-085 投影通道检测，读不写）。

### V2 Stale 不阻止 Delivery

stale 允许导出/出片，但 UI 必须显式标记"valid but outdated projection"
（不伪装最新——C-085 truthfulness 纪律）。

---

## 验收（可测试）

| # | 验收 | 判定 |
|---|------|------|
| A1 | timeline 修改（modification approve）→ timeline 版本 +1，versions/vN+1/ 含 timeline/script/audio/renders 结构 | 结构 + 元数据存在 |
| A2 | script/audio/render 声明 source_version=timeline_vN（N=当前） | 字段匹配 |
| A3 | 构造 source_version 不匹配 → 状态 stale（显式标记，非 done） | stale 标记 |
| A4 | rollback 操作 → 创建新版本（parent/rollback_target/operation=rollback 元数据），v1/v2 历史不可变 | 元数据 + 快照保留 |
| A5 | 现有行为不回归：pytest 884+ 全过 | 全量测试 |

## 不进入 C-087（已有边界）

- 新版本模型（ADR-001 已冻结）
- 新 Patch 系统（M5 Correction 既有）
- 新 Runtime 架构（pipeline 冻结）
- 新 UI 交互模型（Post-Beta）

## 实施边界

C-087 只定义验收行为，不规定代码结构。实现自由演进。

## 路线

```
C-087 Accepted → Implementation → 验收（A1-A5）→ Post-Beta Polish
```
