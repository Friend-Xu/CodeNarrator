# CodeNarrator Capability Map v1.0（产品能力映射）

**日期**: 2026-08-05
**模式**: Product Mode（Architecture Mode 结束——M10 Freeze Review 后不再新增架构模块）

## 定位

把 M1~M10 十个架构里程碑压缩成**用户能理解的能力**。用户不关心
M6 Quality Signal / M7 Impact Analysis / M8 Explanation Engine /
M10 Boundary Matrix——用户关心的是"我能不能用它做视频"。

三层结构（C-074 定位纠偏）中，本文档是**产品层视图**：

```
产品层:  CodeNarrator — AI Technical Content Production IDE
能力层:  Agent-driven Production Workflow（本文档的用户旅程）
架构层:  Governed Production Model（M1~M10，用户不可见）
```

---

## 用户旅程（5 步）

### 1. Create

```
输入:  GitHub Repo / Markdown / 技术文章 / 代码项目
输出:  视频结构 / Script / Scene / Timeline / Assets
对应:  M1~M4
```

### 2. Review

```
用户看到:
  为什么这里这样讲？
  为什么这个动画出现？
  为什么这个章节需要修改？
对应:  M6 + M8
```

### 3. Modify

```
用户:   修改第 3 章节介绍方式
系统:   影响:
        Scene 3 changed
        Timeline affected
        Render outdated
        Final video requires regeneration
对应:  M5 + M7
```

### 4. Regenerate

```
用户:   继续
系统:   生成方案 → 等待确认 → 执行
对应:  M7-03 + M7-04
```

### 5. Deliver

```
输出:  技术视频 / 字幕 / 工程说明 / 源码演示
```

---

## 能力映射表（M1~M10 → 用户能力）

| 用户能力 | 用户语言 | 内部模块 |
|----------|----------|----------|
| Repo → Video | 给我一个项目，出视频 | M1~M4 |
| AI 理解项目 | 帮我讲清楚这个项目 | M2 |
| 可编辑生产链 | 我能改，改完能重做 | M3 / M5 |
| 质量解释 | 为什么这里讲得不好 | M6 / M8 |
| 修改影响分析 | 改这里会影响什么 | M7 |
| 安全 AI 协作 | AI 能帮我但不会乱来 | M10 |
| AI 可信度 | 我怎么知道 AI 说得对 | M9（隐性支撑，用户不可见） |

---

## 内部术语 → 用户语言

| 内部（架构层） | 用户（产品层） |
|----------------|----------------|
| Quality Signal | 这章讲得有问题 |
| Impact Analysis | 改这里会影响后面 |
| Regeneration Plan | 系统知道怎么重新生成 |
| Execution Approval | 你确认了才执行 |
| Explanation Engine | 为什么这样讲 |
| Conversational Review | 直接问 AI |
| Boundary Matrix | AI 能做什么、不能做什么 |
| Artifact Versioning | 每次修改有版本，可追溯 |

---

## 产品差异化（与普通 AI 视频工具）

普通工具：

```
Prompt → 生成 → 结束
```

CodeNarrator：

```
Intent → Artifact → Timeline → Quality → Impact → Human Decision
      → Regeneration → Version
```

核心资产：**一条 AI 可以参与、但不会破坏生产事实的内容生产链**
——支持长期生产（改一章重出一版，事实与版本永远可追溯）。

---

## 用途

- Beta MVP Scope Freeze（P2）的输入：哪些用户能力进入 Beta
- Workspace UX 收敛的输入：用户旅程决定 UI 结构
- Demo Scenario（P3）的输入：旅程每一步都要在 Demo 中真实走通
