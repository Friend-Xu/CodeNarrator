# CodeNarrator Workspace UX Freeze v1.0（生产驾驶舱）

**日期**: 2026-08-05
**前提**: Product Mode（Capability Map v1.0 / Beta MVP Scope v1.0 / Demo Scenario v1.0）
**定位**: Workspace 是 **Production Cockpit（生产驾驶舱）**，不是 IDE——
核心对象是 Project/Story/Scene/Timeline/Production State/Assistant，
不是 File/Folder/Code/Terminal（VS Code 语义不适用）。

---

## 0. 审查结论（现有布局 vs 用户旅程）

现有布局是**架构投影布局**（11 区块按 M 编号纵向堆叠，数据契约全部
真实——优点），但**入口顺序按架构编号而非用户旅程**（问题）。

| # | 问题 | 调整 |
|---|------|------|
| 1 | 无 Source 区（输入源仅 header 一行字符串） | 新增 Source 区（README/架构/技术栈投影） |
| 2 | Script Review 是 Story 雏形但无 Story 概念 | 改名 Story（Story Blueprint 呈现） |
| 3 | Scene 只有 chips（theme/steps） | Scene 卡（视觉/口播/状态） |
| 4 | Agent Context Inspector 是工程面板（"Agent 的眼睛"） | **移出主视图**（调试抽屉，用户不可见） |
| 5 | Assistant 是中间滚动区块（maxHeight 260） | **右侧常驻**（Why?/What changes?/Proceed?） |
| 6 | Timeline 不突出 ✓ | 保留（高级用户，收进 Production） |
| 7 | 创建=文件上传+预设 | 新增 GitHub URL 入口（Beta A. Import） |

**数据契约不变**：所有区块继续读同一批 API（/api/script/workspace、
/production/state、/impact、/plan、/approval、/quality、/agent/*）——
调整只发生在视图组织层，GUI 仍不产生事实。

---

## 1. 主界面布局（冻结）

```
+------------------------------------------------+
| CodeNarrator                                   |
| Project: WhisperX Introduction    [Import]      |
+------------------------------------------------+
|  Source         Story          Production       |
|  GitHub Repo    Outline        Status           |
|  Docs           Script         Quality          |
|  Code           Scenes         Impact           |
|                                                 |
+------------------------------------------------+
|                          Production Assistant  |
|                          (常驻右侧)              |
|                          Why?                  |
|                          What changes?         |
|                          Proceed?              |
+------------------------------------------------+
```

三栏 + 右侧常驻 Assistant。无 Tab 切换（驾驶舱 = 同时可见）。

## 2. 六区职责（冻结）

### Phase 1 — Create：Source
用户关心"AI 有没有理解我的项目"。展示：
```
Repo（URL/名称） · README · Architecture · Important files
· Technology stack
```
数据：M1 SourceBundle 投影（GUI 当前仅 input_source 字符串——UX
收敛时补 Source 投影端点或复用现有工作区数据）。

### Phase 2 — Shape Story：Story（不叫 Script）
技术视频不是写稿，是 Story Blueprint：
```
Why this project exists → Problem → Solution → Architecture → Demo
```
界面按章节列表呈现（chapter_id/title/hook/payoff/口播/画面目标——
数据契约即现有 Script Review 投影，改名 + 结构调整）。

### Phase 3 — Produce：Scenes
进入视频语言，Scene 卡：
```
Scene 01 "为什么需要这个项目"
Visual:  architecture diagram
Voice:   generated
Status:  ready
```
数据：scene_plan + scene_<step_id> 资产投影（M3/M4 契约）。

### Phase 4 — Control：Production（Timeline 收进此处，不突出）
```
Production
 ├── Timeline（高级用户，折叠入口）
 ├── Audio
 ├── Render
 ├── Versions
 └── Final Output 卡（Ready/Stale/Preview/Open Folder/Regenerate）
```
数据：M4-06B 媒体生产链投影 + M7-01 Production State。

### Phase 5 — Trust：Production Assistant（常驻右侧）
不是聊天机器人，三个核心动作（冻结）：
```
Why?           → /api/agent/explain（M8-02 Explanation + Evidence）
What changes?  → /api/script/production/impact（M7-02 Impact）
Proceed?       → Plan + Approval（M7-03/04，人工确认才执行）
```
会话前端 state（M8-03 F6/F7：关闭即丢，无持久化）。

## 3. 首次创建流程（冻结）

```
输入 GitHub URL（或上传文件 + 选创作方向预设）
   ↓
30 秒内看到 Project Understanding（自然语言，非 JSON）
   ↓
Generate Story → 章节结构
   ↓
Generate Scenes → Scene 卡（视觉/口播/状态）
   ↓
Generate Video → 第一版视频（Timeline/Audio/Render/Final）
```

## 4. Beta MVP 验收 = 一个闭环（冻结，5 项）

| 验收 | 用户动作 | 系统响应 | UI 位置 |
|------|----------|----------|---------|
| A. Import | 输入 GitHub URL | 30 秒内 Project Understanding（"This project is: A speech recognition toolkit using Whisper/Pyannote/PyTorch"） | Source 区 |
| B. Story Generation | 点击 Generate Story | 章节结构（Why it exists / How it works / Architecture / Demo） | Story 区 |
| C. Video Production | 点击生成 | Scenes + Voice + Visual + Timeline → 第一版视频 | Scenes + Production 区 |
| D. Modification | "把 Agent Boundary 讲浅一点" | Assistant: This change affects Scene 6, Timeline 04:30-05:20; Need regenerate: Scene 6, Render, Final composition. Proceed? | 常驻 Assistant |
| E. Deliver | 确认 | 新版视频 + 版本（v1/v2） | Production 区 Final Output |

## 5. Demo Scenario 对应 UI（冻结）

CodeNarrator 自演示视频（docs/DEMO-SCENARIO-v1.0.md 9 步）→ UI：

| Demo 步 | UI 位置 |
|---------|---------|
| 1 输入 CodeNarrator Repo | Source 区 Import |
| 2 Agent 理解项目 | Source 区 Project Understanding |
| 3 生成内容（为什么做/架构/核心流程） | Story 区 + Scenes 区 |
| 4 生成视频 | Production 区（真实 mp4） |
| 5 修改"Agent Boundary 讲浅一点" | 常驻 Assistant 输入 |
| 6 Impact 解释（Scene 7 changed / Timeline affected / Render outdated） | Assistant What changes? → Impact 对话框 |
| 7 用户确认 | Assistant Proceed? → Approval 对话框 |
| 8 重新生成 | Production 区 Regenerate |
| 9 新版视频 | Final Output 卡（版本 v1/v2） |

## 6. 调整清单（UX 收敛实施项，冻结范围）

1. 布局重组：单页纵向 → 三栏 + 右侧常驻 Assistant
2. Source 区新增（数据投影待补或复用）
3. Script Review → Story（改名 + Blueprint 结构呈现）
4. Scene chips → Scene 卡
5. Agent Context Inspector 移出主视图（调试抽屉）
6. Assistant 区块 → 右侧常驻面板（三动作快捷入口）
7. 创建流程加 GitHub URL 入口
8. Timeline 保持不突出（Production 内折叠）

**非范围**：不新增 API 契约语义；不改治理流程；不做多 Agent/
自动优化/自动发布。

## 7. 判定标准（延续 Beta MVP Scope）

任何 UX 决策先问：**"它帮助 30 分钟产出视频吗？"** 不帮助 → 不做。
