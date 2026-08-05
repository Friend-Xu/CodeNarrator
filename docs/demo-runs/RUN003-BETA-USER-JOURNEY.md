# C-082 Beta Candidate User Journey Run #003

- 日期：2026-08-06
- 基线：146aa31（Beta Candidate Freeze Review）
- 方式：脚本化陌生用户旅程（零代码修改，只记录）
- 输入：https://github.com/Friend-Xu/CodeNarrator + 纪录片叙事

## User Persona

第一次使用 CodeNarrator 的技术内容创作者。有 GitHub 项目，想做项目介绍视频。
不理解 checkpoint / artifact / timeline / proposal / runtime；只理解
我的项目 / 我的故事 / 我的场景 / 我要修改 / 我要出片。

## Result

**HOLD**

## Cognitive Gaps

### P0-1 Intent Boundary Failure（意图方向反转）

```
用户：
第三章讲简单一点

↓

Intent Parser:

summary

↓

Assistant:

当前生产状态：
audio_manifest current v1
scene_ch_01_s01 current v1
...
```

- 现象："讲简单一点"不在 intent_parser hints 词表（"讲浅"在，"讲简单"不在）→
  修改请求被分类为状态查询——**意图方向反转**（用户说"我要修改内容"，
  系统理解成"我要查看内容"）
- 影响：用户 → Agent 修改闭环入口断裂（同 Run #001 P0-1 模式）
- 证据：Run #003 D-2（"第三章讲简单一点" → summary；C-084 中文数字
  解析已生效但意图层未达）
- 修复方向（用户裁决）：不扩 hints 词表（无限追词），升级 **Intent
  Priority Rule**——修改类意图优先级 > 查询类意图；建立 **Mutation
  Verb Family**（讲简单/讲浅/降低难度/别这么技术化/换个说法/重新解释/
  举个例子/展开一点/压缩一点/删除这部分/调整一下 → modify_narrative）
  后进入 target resolver

### P0-2 Long-running Task Observability Failure（长任务不可观察）

- 现象：UI 承诺"LLM 约 10~30 秒"，实际 8 分钟（plan_axes 单阶段 ~450s；
  llm.py 有 600s 超时保障但 UI 不可见）——无限转圈，无阶段/剩余时间
- 影响：用户无法区分"Agent 正在深度分析" vs "系统坏了"——**系统状态
  欺骗**（比性能问题严重）
- 修复方向（用户裁决）：不先优化耗时，先修状态模型——**Import Job 阶段
  状态**（pending → extracting → structuring → planning_axes →
  building_story → completed）+ UI 显示（阶段 3/5 · 当前动作 · 已耗时）——
  比预测时间重要

### P1

- Scene Accept 后条目不即时刷新（重复点击 400"提案已应用"；已登记 #3，
  Run #003 再现确认）
- Scene 确认无批量（23 次逐个 Accept——"为什么我要一个一个点"；已登记）

### P2

- 空态/对话框工程术语（normalize → plan_axes → compile_storyboard、
  CreativePreset、A-011）
- Story Blueprint 工程引用泄漏（"修改必须走 Proposal（M3 冻结）"、
  "修订经 Proposal 链路（A-007 / C-031）"）
- 活动流旧事件残留（未创建即有"脚本 Step 001 已生成"；已登记 #6）

## Validated（已验证成立）

- ✅ Story 结构自解释（章节标题产品语言 + hook/口播/画面）
- ✅ Scene 生成 23/23（Proposal → Accept → 资产）
- ✅ Proposal 生成（D-1：narrative_unit n_012）
- ✅ 用户拒绝边界（D-1 语义偏差"Agent Boundary"→"agent_sdk"token 子串
  命中——Proposal 透明展示 Target 文本，用户可看出并取消）
- ✅ Target 透明性（Proposal 展示 Target/Impact/候选，无工程日志）

## Beta Decision

**Hold**

阻断：P0-1（意图入口漏捕获）+ P0-2（长任务不可观察）。

已达成信息增益上限——继续 D-3/E 只验证"人工绕过分类器后系统是否工作"，
真实用户不会绕过。E 段（v1 → modify → v2 版本表达）已由 D-1 + Run #002
部分验证；当前真正未知的是"用户能否稳定进入修改链路"——答案：不能。

## 下一轮定义（用户裁决）

**Run #004 = Boundary Repair Validation**（非全流程）

只验证两个输入能否走通：

```
1. 第三章讲简单一点
2. 这里太技术化，换个例子

Natural Language → Mutation Intent → Target Resolver → Proposal → Accept
```

通过后重新跑完整 A→E。
