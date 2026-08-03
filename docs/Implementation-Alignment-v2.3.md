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
| C-016 | MaterialRequest 消费闭环（P1） | 三动作 spec-only（resolve_material 会话态、未暴露、GUI 静态卡） | 三动作落盘持久化（workspace/material_requests.json，刷新后保持）；/api/upload 浏览器上传；GUI 卡片消费投影；**skip → skipped**（显式"缺口已知但不补"，防 Agent 重复提出——修正 5.2 动作描述"保持 open 可后补"与状态表 skipped 的矛盾） | ✅ 已同步（materialize.py / server.py / GUI） |
| C-017 | approve 语义（步骤级状态转移） | 草案 script version++；ArtifactStore.approve 为资产级 bump | 步骤级 approve = update_content 当前指针内容写：**不产生新版本、不改资产级 status**（对齐 4.1 draft→approved 版本不变，防下游假失效）；投影 step.status 取自 step 字段而非资产 status | ✅ 已同步（artifacts.py / script.py / server.py / GUI） |
| C-018 | P1 实现边界（三不做） | — | 不做：自动素材搜索（Agent 能力 M2+）/ 素材质量评分（依赖 QualitySnapshot）/ Material Planner（Agent 自动决定素材）；当前 = Agent 提出需求 + Human 响应（UserWorkflow 4.1 P1 主动） | ✅ 已登记（P1 范围冻结） |
| C-019 | Project Lifecycle Entry（P2） | 无项目创建/切换能力（新建项目为本地 demo） | ProjectService.create：Workspace Bootstrap（§6.1 骨架 + project.json），GUI 不得自行 mkdir（Button → Workflow Action → Service → Bootstrap）；open_project（重启恢复入口）/ list_projects（Shell 切换）；Project State 只 exists/opened（不引入 creating/analyzing/ready）；已存在非空 → 拒绝不覆盖。P2 不做：向导 / 模板系统（M1 仅 default 保留接口）/ 项目管理器 | ✅ 已同步（project.py / mcp_server / GUI） |
| C-020 | Runtime Storage Boundary（存储三层分离） | 根目录平铺（material_requests.json 曾污染 all_artifacts → 投影 500） | runtime entity 归 session/（material_requests.json + snapshot）；派生缓存 stale_index.json（§6.1 命名，替代 .stale_cache.json）；根目录非资产文件统一排除名单（project.json / design_token.json / stale_index）；artifact 当前指针仍居根（§6.1 契约） | ✅ 已同步（artifacts.py / materialize.py） |

## 附：实现边界与代码处置

- **M1 实现边界**：见 UI-Interaction v2.3 第 8 章（✅ 5 项 / ❌ 7 项清单）
- **P1 实现边界**：MaterialRequest 三动作（upload/reference/skip）为唯一闭环；不做素材搜索/评分/自动规划（C-018）
- **旧代码弃用范围**：方案书第十一章（待定——2026-08-03 决议：先 Target Architecture 再 Migration Strategy，代码处置策略确认后补充）
| C-021 | MCP 工具层（C-037 §6 实现落点） | 22 个工具 @mcp.tool() 平权注册，无 authority 区分；绕过路径存在：AI 可全链 rewrite→propose→apply 自完成修订；approve_step / select_outline / reject_proposal 为决策动作无调用方校验 | 工具元数据 authority_required: human\|runtime\|public；human-only（apply_revision / apply_finalize / approve_step / select_outline / reject_proposal）经 UI 确认流（HTTP）+ MCP 权限系统（直连）双防线；Tool availability ≠ Authority enforcement | ⏳ 已登记（C-037 落档 2026-08-04；M3 实现时标注 + 防线显式化；不引入 caller context 身份层——单用户本地架构 YAGNI） |
