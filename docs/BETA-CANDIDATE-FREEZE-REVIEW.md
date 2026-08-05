# Beta Candidate Freeze Review

- 日期：2026-08-05
- 基线：c822d12（C-085 Status Truthfulness）
- 状态：Beta Candidate 冻结清单确认（C-077 ~ C-085 全部 ✅）

## v0.1 Freeze 批准（用户裁决 2026-08-06，Run #005 PASS）

```
Run #005: PASS
CodeNarrator: Beta Candidate v0.1
Decision: FREEZE APPROVED
```

### Included（冻结）

- Pipeline：Import / Story / Scene / Production / Modification / Deliver
- 核心原则：Proposal before mutation / Human accept boundary / Version
  preserved / Difference explainable / Runtime observable

### 不冻结（Post-Beta）

| 项目 | 原因 |
|------|------|
| P1 #3 Accept 后刷新 | UX 缺陷，不影响闭环 |
| P1 #4 Render Version Semantics | 需要 ADR 定义 |
| P2 空态优化 | 产品 polish |
| 工程术语隐藏 | UX polish |
| type hygiene | 工程质量 |

### 后续路线（冻结）

```
ADR-001 Artifact Version & Render Semantics（设计 → 审查）
    ↓
P1 #3 Accept 状态一致性
    ↓
P2 UX 清理
    ↓
Type Hygiene
```

> 最高价值工作顺序：版本语义 > Accept 一致性 > UX 清理 > Type Hygiene。
> 版本语义不冻结，Timeline Patch / Render Cache / Resume / Export Runtime
> 都会出现漂移。

## 1. Beta 必须已完成

| 能力 | 契约 | 证据 |
|------|------|------|
| 唯一入口 | C-077 Navigation Boundary | 单一 Production Workspace + 导航收敛 |
| Production Workspace | C-078 Phase 1-A | Production Cockpit（Source/Story/Production + Assistant） |
| Progress Summary | C-079 | 顶部状态条 = 用户视角（Repository/Story/Scenes/Production/Final） |
| Scene Card | C-081 | 场景卡（Visual/Voice/Status）→ Proposal → Accept |
| Subtitle Preview | C-081 | timeline 只读投影（boundaries 派生，非 LLM） |
| Audio Preview | C-081 | manifest 只读透传试听 |
| Modification Loop | C-083 | 意图 → Target Resolver → Proposal → Impact → Approval → 版本 |
| Approval | C-083/M7-04 | Human Decision → Artifact Version（C-036 Rule 4） |
| Regeneration | C-083 | 批准后 audio/timeline/render/final 重生成（v2 != v1） |
| Deliver v1/v2 | C-083/M6 | v1/v2 并存 + 差异可解释（Run #002 实测） |
| Status Truthfulness | C-085 | audio status 来自真实 artifact completeness（missing/partial/done） |
| Resolver 兼容 | C-084 | 中文数字章节（第三章 → ch_03），提示与解析能力一致 |

Beta 验收核心（Import → Story → Scenes → Production → Modification → Impact →
Approval → Regeneration → Deliver）已在 Run #002 真实跑通（23 分钟，v1/v2 并存）。

## 2. Beta 明确延期（冻结）

| 项 | 状态 | 说明 |
|----|------|------|
| Render stale 语义 | **ADR-001**（单独裁决） | 生产一致性策略：final 是否允许引用 stale intermediate（方案 A 强制最新 render / 方案 B 明确 stale provenance；Beta 倾向 A 简化用户模型） |
| Scene Accept refresh | Post-Beta（C-086） | 纯 UI 状态同步（accept → invalidate → refresh） |
| Chapter → Scene 范围扩展 | Post-Beta | "第X章"解析粒度语义策略（#5） |
| Activity Stream workspace isolation | Post-Beta | 活动流事件绑定 workspace id（#6） |
| Retry 详细进度 | Post-Beta | 重试期间章节级进度（#7） |
| Legacy View Type Hygiene | Post-Beta | typecheck 2 个既有错误（旧 Overview 代码，git diff 无新增；修复易触发 Legacy Migration 范围扩大，与 C-078/C-080 冲突） |

## 3. Beta Candidate 最终验证（Run #003 设计）

与 Run #002 的区别：Run #002 是工程验收（开发者验证产品）；Run #003 接近
**用户验证产品**——验证"一个陌生用户是否可以从零开始完成一次生产循环"。

目标：不是找 bug，而是证明产品稳定。

重点观察（用户认知模型）：

- 是否理解 Production Workspace（三栏结构：Source/Story/Production + Assistant）
- 是否理解 Scene Card（Proposal → Accept 的意义）
- 是否知道什么时候等待、什么时候操作（LLM 阶段 vs 用户决策点）
- 是否知道修改后为什么需要重新生成（v1/v2 差异可解释）

执行方式（待用户裁决）：
- 脚本化旅程 vs 真人操作（观察真实困惑点）
- 全程记录：用户动作 / 停顿 / 困惑 / 帮助请求
- 产出：认知模型缺口清单（进 Product Polish）或 Beta Pass

## 路线（已冻结）

```
C-077 ~ C-085 ✅ → Beta Candidate
        ↓
Run #003 用户旅程验证
        ↓
Beta Candidate v0.1 Freeze / 修正
        ↓
ADR-001 Render Version Semantics
        ↓
Post-Beta Polish（#3/#5/#6/#7 + type hygiene）
```
