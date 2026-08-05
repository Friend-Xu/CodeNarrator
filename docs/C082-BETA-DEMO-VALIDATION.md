# C-082 Beta Demo Validation Contract（Beta Demo 产品验收）

> 用户裁决 2026-08-05。上游：P3 Demo Scenario v1.0（9 步）/ C-077~C-081（产品表面收敛）。
> 性质：**产品验收，不是 Demo 制作**——验证"第一次打开 CodeNarrator 的
> 技术创作者，能否通过 Production Workspace 完成一次完整生产闭环"。
> 系统已完成收敛（M1~M10 架构证明 → C-077 Runtime 收敛 → C-078 唯一入口
> → C-079 用户状态投影 → C-081 Scene/Production 能力补齐 → Beta Demo 验证）；
> 此时继续人工探索会重入工程视角，直接用目标用户路径验证。

---

## 一、验收对象

**CodeNarrator 自介绍视频**：

- 输入：GitHub Repo（CodeNarrator 自己）
- 输出：技术介绍视频 v1
- 中间一次修改："把 Agent Boundary 部分讲浅一点"
- 最终：v2

## 二、9 步 → Production Workspace 映射（2026-08-05 现状核查）

| P3 步 | 动作 | Workspace 路径（现状） |
|---|---|---|
| 1 | 输入 CodeNarrator Repo | Production Workspace → 创建工作区 → GitHub URL + 预设（唯一入口，无旧 Project 概念） |
| 2 | Agent 理解项目 | Source 区投影：input_source + checkpoint normalize→plan_axes→compile_storyboard（LLM 10~30 秒） |
| 3 | 生成内容（为什么做/架构/核心流程） | Story Blueprint（章节/hook/口播）+ Scenes（scene_plan + Scene Card） |
| 4 | 生成视频 | Scenes → Generate Scene Proposal → Accept → Run Production Chain（audio→timeline→render）→ 生成最终视频 |
| 5 | 修改："把 Agent Boundary 部分讲浅一点" | Assistant（Why? / What changes? / Proceed? 唯一 AI 入口） |
| 6 | 系统解释影响 | Assistant Impact（production/impact/analyze——只解释不越权） |
| 7 | 用户确认 | Approval（production/approval——Human 裁决） |
| 8 | 重新生成 | Regeneration（approval 后重跑链） |
| 9 | 得到新版 | Deliver（final v2 + Open Folder / Preview） |

## 三、A-E 五阶段验收（用户裁决冻结）

### A. Import
用户理解："我把项目交给 CodeNarrator，它开始理解。"

- ✅ Source 区投影 Repo / README / Architecture / Files
- ❌ 不是 JSON 配置入口
- ❌ 无旧 Project 创建概念（create_project/open_project 不可见）
- 30 秒内进入理解状态

### B. Story
用户理解："AI 生成的是视频叙事结构，不是代码摘要。"

- ✅ Blueprint：Why / Problem / Solution / Architecture / Demo 结构自然
- ✅ Steps 可理解（非工程术语）
- ✅ Review 存在但不恢复旧 Step Approval（无 Approve → Pipeline continue）

### C. Scenes
用户理解："每个章节都有表达设计。"

- ✅ Scene Card：Narration Style / Voice Character / Visual Direction / Status——像创作卡片
- ❌ 无模型选择器
- ❌ 无生成按钮（Scene Proposal/Accept 是既有独立流，不在卡片上）

### D. Modification（最重要）
输入："把 Agent Boundary 部分讲浅一点"

- ✅ Assistant：Why? → What changes? → Proceed? 链路
  `User Intent → Impact → Plan → Approval → Regeneration`
- 重点展示：**AI 理解变化影响，但不会越权修改**（不是展示 AI 聪明）

### E. Deliver
- ✅ v1 / v2 同时存在（版本事实可查）
- ✅ Final 状态正确（Production Progress / Final Ready / stale 语义）
- ✅ 版本差异可理解

## 四、问题记录规则（用户裁决冻结）

Demo 过程**不记录**"哪里不好看"；只记录三类：

| 类型 | 定义 | 例子 |
|---|---|---|
| **P0 产品断裂** | 用户不知道下一步在哪 / Assistant 不知道找什么 / Story-Scene-Production 之间跳跃 | 创建后不知道去哪生成场景；Assistant 对修改意图无响应 |
| **P1 能力缺口** | 必须人工操作但没有入口 / 需要解释但没有投影 | 修改后无法触达重生成；无版本差异展示 |
| **P2 体验优化** | 卡片布局 / 文案 / 动画 | Scene Card 信息密度；文案措辞 |

问题只进三个桶（不产生新里程碑/新能力）：

```
Beta Blocker      → 必须修复才能验收（P0 为主）
Product Polish    → Beta 期间可修（P1/P2 部分）
Post-Beta Backlog → 记录不修（P2 为主）
```

## 五、Beta MVP Pass 标准（P2 成功标准 + 收敛后对齐）

1. **全流程真实产物**：视频、字幕、版本全部真实生成，无 mock
2. **修改→影响→确认→再生成闭环**真实走治理链（Proposal/Approval 可追溯）
3. **30 分钟内完成**（第一次打开 → 产出 v1 + 修改 → v2）
4. 视频内容有效：观众看完理解"CodeNarrator 是什么、为什么值得用"

## 六、明确禁止（用户裁决）

- ❌ 本轮不产生 M11 / M12 / M13
- ❌ 不产生 Agent Enhancement / Automation Enhancement / Governance Enhancement
- 发现问题只进入三桶（Beta Blocker / Product Polish / Post-Beta Backlog），不进入架构扩张

类型: 边界冻结（Beta Demo Validation Contract） | 涉及: docs | 状态: ✅ 已冻结（用户裁决 2026-08-05；冻结后实跑 Demo）
