# CodeNarrator v2.3 — 实现对齐日志（Implementation-Alignment v2.3）

> 日期：2026-08-03 | 目的：实现文档（M1 实现拆解）与规格契约（三文档）的对齐项登记
> 规则：本表只登记**实现侧变更**，不改变产品规格；规格变更走 docs/Spec-ChangeLog-v2.3.md。
> 状态约定：修改实现文档后销账。

| 编号 | 位置 | 现状 | 目标 | 状态 |
|------|------|------|------|------|
| C-010 | 拆解 step 2（Artifact Runtime） | `write(name, data, generated_from: list[str])`；mark_stale/clear_stale/stale_list；字段 `_version/_updated_at` | 与 Runtime-State 6.4 契约差异表对齐：generated_from 带版本 `{artifact, version}`；无 mark_stale（stale 纯计算 + 索引缓存）；字段去下划线（version/status/updated_at） | ✅ 已同步（拆解 step 2） |
| C-011 | 拆解 step 8（UI） | 极简 UI 单页（Agent Activity + 预览 + Artifact 摘要） | React+Vite+TS 三视图（Overview / Step Review / Scene Preview）+ 五组件 + ActivityStream 常驻右列（UI-Interaction v2.3） | ✅ 已同步（拆解 step 8） |
| C-012 | 拆解 step 4（改写循环） | "初稿 + 改写循环 + Feedback Impact" | 注明 M1 改写循环 = 步级字段级修改（narration/visual_hint/duration），走 Revision Proposal 流；全文重写为 M3（UserWorkflow 4.2） | ✅ 已同步（拆解 step 4） |
| C-013 | 拆解 step 3（materialize） | 素材收集 + 视觉素材清单 | 补 MaterialRequest 机制落地（A-001 占位符渲染 / A-002 示意分级 / A-005 Asset 泛化） | ✅ 已同步（拆解 step 3） |
| C-014 | 拆解 step 9（端到端验收） | 三指标（Scene Coverage / Element Stability / Renderer Exception） | 加"单步反馈修改"验收场景（Revision Cost：单步反馈 → 只重生成该步下游，其他资产 mtime 不变） | ✅ 已同步（拆解 step 9，采纳） |
| C-015 | 拆解 step 7（两段式高风险示例） | "两段式高风险示例" | 命名与 Runtime-State 5.3 对齐：Approval Transaction（propose → apply/cancel） | ✅ 已同步（拆解 step 7） |

## 附：实现边界与代码处置

- **M1 实现边界**：见 UI-Interaction v2.3 第 8 章（✅ 5 项 / ❌ 7 项清单）
- **旧代码弃用范围**：方案书第十一章（待定——2026-08-03 决议：先 Target Architecture 再 Migration Strategy，代码处置策略确认后补充）
