# C-083 Modification Loop Boundary（修改闭环边界）

> 用户裁决 2026-08-05。上游：C-082 Run #001（Beta Blocker P0-1）。
> 性质：**Beta Blocker 修复契约，不是能力扩张阶段**——只修复用户旅程断裂
> （Modification），不创建 Phase 1-D / M11 / Agent Enhancement。
> 定位：**CodeNarrator 已经会生产，但还不会陪用户修改生产结果**——C-083 只解决这一件事。

---

## 一、根因（Run #001 代码级定位）

**P0-1 Modification Intent Parsing Failure**

- 现象：输入"把 Agent Boundary 部分讲浅一点"→ Assistant 返回 summary（生产状态清单）
- 代码根因：`src/modules/agent_review/engine/intent_parser.py` v0.1 确定性规则
  只有四类 hint——explanation（为什么/解释）/ action_request（重新生成/修复/
  执行）/ context_view（状态/当前）/ **其余 → summary**。
  **修改意图（修改/调整/讲浅一点/缩短/展开/删除/增加）没有任何 hint 类别**，
  全部落进 summary。
- 治理链本身没有失败：动作词"重新生成最终视频"→ action_request →
  Regeneration Approval → 批准 → 执行 ✓（M8-03/M7-04 边界成立）
- 失败点精确位于：`用户意图 → 理解`——不是 `Approval → Execution`

**不是** Agent 能力不足，而是 Assistant 入口语义仍是：

```
Question → Explain（AI Documentation Assistant）
```

需要变成：

```
Modification Intent → Change Proposal（Production Assistant）
```

## 二、目标

只打通一条链：

```
用户表达修改意图
        ↓
Change Proposal（目标定位 + 变更说明 + 候选）
        ↓
Impact Preview（复用 M7-02）
        ↓
Approval（复用 M7-04）
        ↓
Regeneration（复用既有生产链重跑）
        ↓
v2 != v1
```

核心不是"让 AI 改"，而是"让 AI 把用户想改什么转换成一个生产变更请求"。

## 三、明确禁止（用户裁决）

- ❌ **Agent 自动修改**：用户说"改浅一点"→ AI 直接改 Scene——直接违反 M10
- ❌ **恢复旧修订流**：MCP tool + approve_step（C-080 已证明是旧 Runtime 思维）
- ❌ **通用 Agent Intent System**：Intent Classifier / Action Planner /
  Autonomous Rewrite Engine——会重新打开 M11
- ❌ 不新增治理链（Proposal/Impact/Approval/Regeneration 全部复用现有）

## 四、范围（允许）

### 1. Assistant 修改意图识别（intent_parser 扩展）

新增 modification hint 类别：

```
修改 / 调整 / 换一种表达 / 讲浅一点 / 缩短 / 展开 / 删除 / 增加
```

→ `modification_request`（新增 request_type；接口可替换 LLM 的位置冻结不变）

### 2. 修改目标定位

输入："把 Agent Boundary 部分讲浅一点"

解析：

```
target:   scene/chapter 包含 "Agent Boundary"（project_ir 章节/节点标题
          + narration 文本模糊匹配；无匹配 → 询问用户指定）
operation: simplify_narrative
intent:   audience_accessibility
```

### 3. Change Proposal 生成（AI 只产候选，不落盘）

```
Change Proposal
  Target:   Scene 06（narration_ref）
  Current:  介绍 Agent Boundary 原理
  Proposed: 减少技术细节，增加类比说明（候选 narration 文本）
  Impact:   Scene 06 / Timeline 04:30-05:20 / Voice regeneration required
```

候选生成复用 A-007 语义（LLM 只产候选不落盘），**作用对象是新链
`planning/script.json` 的 narration 文本**（audio/timeline/render 的输入）；
**不是**旧 MCP 修订流。

### 4. 复用现有治理链（不新增）

```
Change Proposal
  ↓ 现有 M7-02 Impact（影响 Scene/Timeline/重生成原因）
  ↓ 现有 M7-04 Approval（approvedBy=user）
  ↓ 批准后：候选落盘（Human Decision → Artifact Version，C-036 Rule 4）
  ↓ 现有生产链重跑（audio → timeline → render → compose）
```

## 五、验收标准（用户裁决 M1~M6）

| 验收 | 标准 |
|---|---|
| **M1** | 输入"把 Agent Boundary 部分讲浅一点"→ 输出**不是 summary**，必须是 Modification Proposal |
| **M2** | Proposal 必须有 Target / Change Intent / Expected Impact |
| **M3** | 必须进入 Approval——不能直接修改 |
| **M4** | 批准后生成 v2 != v1 |
| **M5** | M9/M10 evaluation 不受影响（Evaluation 全过） |
| **M6** | **Version Integrity**（2026-08-05 审查补入）：v1 artifact 未修改（immutable），v2 是新版本——这正是 CodeNarrator 与普通 AI 写稿工具的差异 |

## 五bis、审查落回（2026-08-05 用户裁决冻结三个补充约束）

1. **Intent Parser 只负责分类，不负责目标定位**：
   - parser 输出 `{intent_type, confidence, raw_text, scope_hint}`——不做 target 解析；
   - 拆三层：`Intent Detection → Modification Resolver → Change Proposal`；
   - 否则"第二章节奏慢一点/少讲代码多讲思想"会把 parser 变成巨大规则系统 → 滑向 M11。
2. **ModificationProposal 必须作为独立 proposal artifact，不直接修改 script.json**：
   - 属于 proposal layer 不是 script artifact layer；
   - 生命周期：`draft → impacted → approved → applied → superseded`
   -（不复用 Timeline Patch 生命周期名称，避免混淆）；
   - 批准后：proposal apply → **新 story_plan（script.json）版本** → scene/生产重生成——
   **不覆盖原文件（ArtifactStore 版本化）**；`v1 remains immutable，v2 derives from approved change`。
3. **第一版 Target Scope 限定三层**：`Chapter / Scene / NarrativeUnit`；
   - 不支持 Word / Sentence / Timeline timestamp（Timeline 修改属另一边界）；
   - 不做全文搜索 / embedding retrieval / semantic graph（避免进入 Agent Memory/Retrieval 系统）。

**实施顺序（用户裁决，不要先改前端）：**

```
Proposal Model → Intent Resolver → Impact Integration → Approval
Integration → Assistant UI → Regeneration → Demo Run #002
```

## 六、随 C-083 处理 / 不进 C-083

**P1-2 两步出片（随 C-083 收）**：UI 合并为单一入口 "Produce Video"
（内部仍是 audio→timeline→render→compose，**不改 runtime**）。

**P1-3 Scene Accept（Product Polish，不进 C-083）**：35 个逐个 Accept 可接受，
"Accept All / Review Changes" 进 Product Polish 桶。

**P2 项**（Scene Card Visual 引导 / 创建耗时 / Intent Check 技术语言）进
Product Polish / Post-Beta Backlog 桶，不在本契约。

## 七、实施边界

**Allowed：** agent_review（intent_parser + orchestrator modification 分支）/
前端 Assistant 展示与交互 / script_api（Proposal 落盘只读辅助或既有端点）/
script.json narration 候选应用（批准后）。

**Forbidden：** runtime / artifact schema / pipeline / approval 链修改 /
M10 权限模型 / 新测试框架。

类型: 边界冻结（Beta Blocker 修复契约） | 涉及: src/modules/agent_review / GUI/App.tsx / src/ui/script_api.py | 状态: ✅ 已冻结（用户裁决 2026-08-05；实施需按契约单独授权）
