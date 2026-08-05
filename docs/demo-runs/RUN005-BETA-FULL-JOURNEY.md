# C-082 Beta Candidate Full Journey Run #005

- 日期：2026-08-06
- 基线：0f5e81c（C-086 实施）
- 方式：完整 A→E 旅程（C-086 修复后实证）
- 输入：https://github.com/Friend-Xu/CodeNarrator + 纪录片叙事
- 代码状态：零修改（Run #005 期间）

## Result

**PASS**

## 分步记录

### A Import（C-086-B 实证）

| Step | 结果 |
|------|------|
| 创建触发 | 对话框显示"正在分析，耗时取决于内容规模和模型响应。"（时间承诺规则生效——伪精度文案已移除） |
| 阶段可见性 | ✅ "阶段 2/3 · 分析章节关系 · 已运行 00:10 → 01:40"——阶段 + 当前动作 + 已耗时实时递增（来自 checkpoint 真实派生，前端只轮询不模拟） |
| 完成 | ~5.5 分钟全链（plan_axes 慢但**用户明确知道系统在处理什么**——Run #003 P0-2 修复验证通过） |

### B Story

8 章（项目概览 → 快速开始 → 受众模式 → LLM 后端 → 架构详解 → Python API → 开发与测试 → 环境要求），标题产品语言，hook/口播/画面结构自解释。✅

### C Scenes

28/28 Proposal → Accept（scene 资产 v1）。✅（P1 #3 Accept 后条目不刷新仍存在——Post-Beta）

### 生产链 v1

audio 8/8 → timeline v1 → render v1 → final v1（~60 秒）。✅

### D Modification（C-086-A 实证）

| 输入 | 结果 |
|------|------|
| 第三章讲简单一点 | ✅ modification_request → 解析 ch_03_s01 → Change Proposal（Impact 110.7-123.0 + 候选 n_008）→ **批准 → script v2** |
| 这里太技术化，换个例子 | ✅ modification_request（**不再 summary**——Run #003 P0-1 修复验证通过）→ 无目标时引导指定范围 |

### E Deliver

- v1/v2 并存：final_artifact_v1+v2 / audio_manifest_v1+v2 / timeline_v1+v2 / script v1+v2 全保留 ✅
- 差异可解释：n_008 v1"支持五种受众模式…调整讲解的侧重点和术语密度" → v2"有五种模式…给谁讲，它就知道怎么讲得更合适"（口语化简化清晰）✅
- Final Output：Ready · video.mock · 6:26 · timeline v2 ✅
- （render 仍 v1——P1 #4，ADR-001 待裁决）

## 认知缺口（修复后剩余）

### P1（Post-Beta / ADR）

- Scene Accept 后条目不即时刷新（#3，C-086 处理）
- Render stale 未随修改重跑（#4 → ADR-001 Render Version Semantics）

### P2（Post-Beta Backlog）

- 空态/对话框工程术语（normalize → plan_axes、A-011、A-007/C-031、M3 冻结）
- 活动流旧事件残留（#6）
- typecheck 既有错误（Legacy View Type Hygiene）

## Beta Decision

**PASS**

C-077 ~ C-086 全部闭环；Run #003 的两个 P0（意图边界、Import 可观察性）
经 C-086 修复并在 Run #005 完整旅程中实证通过。

**CodeNarrator 达到 Beta Candidate v0.1**——下一步：Beta Candidate v0.1 Freeze
确认 → ADR-001 Render Version Semantics → Post-Beta Polish（#3/#5/#6/#7 + type hygiene）。
