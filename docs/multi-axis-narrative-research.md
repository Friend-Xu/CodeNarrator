# 多轴线叙事系统 — 竞品调研报告

> 调研日期: 2026-06-01 | 覆盖来源: 30+ | 领域: 竞品工具、影视编剧、游戏叙事、好莱坞工业流程

---

## 一、最接近的竞品：StoryBreak — 三线并行时间轴

StoryBreak 的创作者就是因为需要 **"三条独立时间线并排显示"**（现在 / 过去 / 支线）才做的这个工具。

**数据模型**:

```
Project
 └─ Timeline[] (columns: "Present Day", "Past", "Subplot")
      └─ Card[] (title, content, notes, status, characters[], beatMarker)
           └─ Connections[{to, type: setup_payoff|plant_reveal|foreshadow_callback}]
```

**核心理念**: 多列并行的卡片时间轴 → 一键折叠为线性主序列。这就是七线系统的 UX 原型。

来源: [StoryBreak](https://storybreak.app)

---

## 二、竞品工具矩阵

| 工具 | 并行时间线 | 角色弧追踪 | BGM+情绪协同 | 叙事节拍 | 知识图谱 | 开源 |
|------|-----------|-----------|-------------|---------|---------|------|
| **StoryBreak** | Yes (column) | Auto-detect | No | 4 套系统 | No | No |
| **StoryCore-Engine** | Yes (graph) | Full GraphRAG | Yes (emotional RAG) | No | Yes | Yes |
| **AI-Cine-Studio** | No | Manual | Yes (auto-duck) | 5-stage | No | Yes |
| **M Studio** | No | Locked refs | Manual | Scene headings | No | No |
| **Pictory** | No | None | Mood-matched | None | No | No |
| **Descript** | Yes (tracks) | None | Manual | Scenes (`/`) | No | No |
| **Throughline** | No (single spine) | Yes (Character Row) | No | Templates | No | No |
| **Scyn** | No | By character/subplot | No | Cause-effect nodes | No | No |

### 各工具详细

**StoryBreak** — 虚拟软木板，多列并行 Timeline + Scene Card。每张卡片: 标题、内容、笔记、冲突字段、连接 (Setup/Payoff, Plant/Reveal, Foreshadow/Callback)。节拍标记可叠加 4 套结构系统。一键折叠为线性脚本。导出: Fountain, PDF, CSV, HTML Treatment, Story Bible。

**StoryCore-Engine** — 最复杂的数据模型。基于 GraphRAG 的知识图谱，节点类型: 角色、地点、物体、事件，有向关系边。三个子系统: Emotional Graph RAG (18+ 语义模式)、Timeline Reconstruction (按场景重建时间流)、Character Arc Tracking (跨场景追踪角色演化)。Production Bible 强制结构约束。唯一明确协调 BGM + 情绪 + 叙事的工具。

**AI-Cine-Studio** — 桌面 IDE，5 阶段工作流。三栏布局: 左=Action Beats 按时间线分解，中=标准剧本格式，右=AI 助手面板。多轨音频: Dialogue Track (TTS) + SFX Track + Music Track (BGM)，auto-ducking 混音导出。两个专门 AI 角色: Script Advisor (编剧) 和 Visual Director (分镜/视频)。

**Descript** — "文档即时间线"。Sequence 是多轨容器 (最多 14 轨)，所有轨保持同步。Script track 将转录文字映射到精确时间位置。Scenes (输入 `/` 创建) 是视觉幻灯片。多轨编辑达到帧级精度。但没有叙事规划层。

**Throughline** — 三行卡片系统: World Row (场景)、Character Row (角色)、Beat Row (故事脊柱)。每张 Beat Card 链接到角色和场景。内建节拍模板。单时间线，无并行线程支持。

**Scyn** — 空间因果映射。节点 (场景、节拍、事件) 在画布上通过有向边连接，表示因果关系。可按章节、角色、支线、颜色过滤。最佳用途: 推理叙事逻辑 (什么导致什么)。

---

## 三、影视编剧：六大多线叙事框架

### Linda Aronson 的六种并行叙事形式

| 形式 | 核心 | 代表作 |
|------|------|--------|
| **Tandem Narrative** | 同主题，不同冒险 | *Crash, Traffic* |
| **Multiple Protagonist** | 同团队，同冒险 | *Saving Private Ryan* |
| **Double Journey** | 两个人生并行 | *Brokeback Mountain* |
| **Double Narrative Flashback** | 侦探式逐步揭示动机 | *The Hours* |
| **Consecutive Stories** | 苍蝇眼式生活观察 | *Pulp Fiction* |
| **Fractured Tandem** | 基于死亡恐惧的侦探结构 | *21 Grams, Babel* |

**核心原则**: "内容决定形式" — 选错形式，怎么写都不对。每种形式对三幕结构有不同的操作方式 (乘法、碎裂、截断)。

### Blake Snyder 的 Beat Sheet 多线程法 (*Save the Cat!*)

15 拍结构是行业基准。多线程关键洞察:

- **每条 POV 线各自一张完整的 15 拍表** — "如果值得给 POV，就值得给完整的 beat sheet"
- 角色可以**共享节拍** (两个角色互为 B Story，共享 All Is Lost 时刻)
- 指定一个角色为 **"唯一真主角"** (变化最大、最先出场、篇幅最多)
- 可选的**"世界节拍表"**追踪场景的政治/社会转变
- **并行节拍**: Catalyst/Debate/Break into Two 镜像 All Is Lost/Dark Night/Break into Three — 前者是被动反应，后者是认知后的主动选择
- 4 条 POV = 4 张 beat sheet + 1 张"集成表"显示交织情况 → 节拍聚集处 = 节奏问题

### Dan Harmon 的 Story Circle (*Community / Rick & Morty*)

8 步圈: **You → Need → Go → Search → Find → Take → Return → Changed**

白板法: 7 个角色、6 季。每个角色每集一个圈:

- 同一场景中角色处于不同圈位 = 戏剧张力 (一个在 Step 4 "Search"，另一个在 Step 6 "Take" = 同一时刻不同意味)
- 错开高潮点: 不让两个角色在同一集同时达到 Step 5/6
- 配角允许不完整圈
- 扩展: **ARCS Spiral** (心理层) — 4 拍 (Assault → Resist → Crack → Shift) 每个 Story Circle 步内跑 3-5 遍

### Nolan 的"规则集"法

开写前定义几何结构约束，贯穿全片:

| 电影 | 规则 |
|------|------|
| *Following* | 交叉剪辑模式 1-4-7 / 2-5-8 / 3-6-9 (三个时间阶段按位置交织) |
| *Memento* | 倒叙 + B&W 插叙，彩色越来越不主观，B&W 越来越主观 |
| *Oppenheimer* | 两条线 ("Fission"/"Fusion") 编织，一条主观彩色、一条客观 B&W，找"诗意回响" |
| *Dunkirk* | Shepard Tone 概念映射到叙事 → 永远有一条故事线处于危机时刻 |

**关键**: 按结构顺序写，不按时间线写再重排。"剧本这个文档本身就要拥抱剪辑。"

---

## 四、BGM + 情绪协同：好莱坞工业流程

### Spotting Session (定点会)

导演 + 作曲 + 音乐编辑为每个 cue 决定:

| 参数 | 含义 |
|------|------|
| 起止时间码 | cue 的精确入点和出点 |
| 音乐知道什么 | 可以预示未来，不能泄露反转 |
| Hit Points | 新信息改变情绪/能量的精确时刻 |
| Tempo | 速度比和声更决定情绪 — 速度 = 情绪节奏 |

### 情绪弧评分参数

| 维度 | 范围 | 示例 |
|------|------|------|
| **Valence** | 暗 → 亮 | 危险 → 安全 |
| **Size** | 亲密 → 史诗 | 独白 → 群战 |
| **Movement** | 能量 | 静止 → 狂奔 |
| **Gesture** | 音乐隐喻 | 上升音阶 = 希望 |

### 主题架构法 (Christopher Caliendo)

先建完整主题地图，再写一个音符:

| 主题类型 | 特征 |
|---------|------|
| **Identity / Suppressed Self** | 完整版只出现一次，其余全为碎片 |
| **Truth / Uncanny** | 几乎大调但低半音解决 |
| **Memory / Guilt** | 碎片引入于无关场景之下 |
| **Contamination** | 两个已有主题叠三全音 |
| **Public Self / Performance** | 唯一清晰的大调主题；回想时变阴暗 |

每个主题沿 4 维度独立进化，但保留不可妥协的识别特征 (旋律轮廓、节奏比)。

---

## 五、游戏叙事：最成熟的多轨同步架构

### 三层架构 (Ink / Yarn Spinner / StoryTangl 通用)

```
Fabula (Graph)     →  所有可能的事件、角色、关系
Episodic (VM)      →  遍历 + 依赖解析 + 状态突变
Syuzhet (Journal)  →  线性输出: 文本、选项、媒体
```

直接对应 CodeNarrator: **Outline → Scene Builder → HTML/Video**

### Ink 的线程系统

- `"thread"` 指令**克隆整个 callstack**，分支出新的执行流
- 多个线程同时运行，输出交错到共享 `outputStream`
- `"done"` 关闭单个线程，`"end"` 终止所有线程并展开 callstack
- 多线故事的每一"线"就是一个 thread，在同一 runtime 中并行推进

### Ink 数据结构: 统一的 Container 类型

整个 Ink runtime 基于一个通用集合类型 **Container** (JSON 数组):

```
[5, 6, null]   ← 同时是 ordered array 和 named dictionary
```

最后一个元素是 `null` 或持有 `#n` (名称)、`#f` (位标志)、命名子容器。位标志追踪访问次数和回合索引。通过点分隔路径导航: `building.entrance.3.0`。

### Yarn Spinner 的节点图

编译管道: `.yarn` 文件 → ANTLR 解析 → 编译为 bytecode + Strings Table + Metadata Table → Dialogue Runner (协程式栈 VM) 执行。

```
Node (title: header + --- body + === end)
  └─ Line (原子对话单元, 自动分配唯一 ID)
  └─ Option (玩家选择, -> 标记)
  └─ Command (<<command args>> 触发游戏事件)
```

`<<jump NodeName>>` 创建有向边，形成可视化节点图。编译器可检测所有不可达内容。

### Disco Elysium 的修辞法

| 技术 | 说明 |
|------|------|
| **Micro-reactivity** | 上千个 boolean 触发的文本变体 ("你剃胡子了吗?") |
| **River structure** | 分支必然汇合 — 玩家觉得自由，作者保持控制 |
| **Detour / hold-up** | 循环返回主分支，技能检定门控 |
| **Radical asymmetry** | 同一场景可以是旁支内容或叙事高潮，取决于单个检定结果 |
| **Writer = Narrative Designer** | 一个人设计结构同时为每个角色写文本 |

### ProseCreator 的 9 层并行上下文注入

每个 beat 生成前并行查询:

```
1. Character states (PostgreSQL)
2. Location logic (Neo4j)
3. Plot thread states + dependency chains (Neo4j DEVELOPS edges)
4. World rules
5. Timeline ordering
6. Voice profiles (Big Five personality integration)
7. Tone settings
8. Trope execution states
9. World element coherence
```

然后 **10 维 ContinuityEngine** 并行验证全部 9 层 + plot advancement。

### CtrlMovie — 完整电影级多轨编辑器

每个 segment 携带自己的时间线:
- 多声道音频 + 每轨音量曲线
- 帧精确字幕定位
- 决策时间条 + jump guards
- 内联 Lua actions (变量变更、收集品、音频 cue)
- 可锁定的已完成时间线

全部在同一个编辑器: 故事图 + 画面 + 音频 + 字幕 + 本地化 + 验证 + 母带。

### 叙事中间件数据模型对比

| 系统 | 格式 | 关键数据结构 |
|------|------|-------------|
| **Ink** | `.ink` → JSON | `Container[]` (有序+命名), `ChoicePoint` (位域标志), 点路径引用 |
| **Yarn Spinner** | `.yarn` → bytecode | Node (headers+lines+commands+options), control flow graph |
| **Articy:draft** | 专有节点图 | Fragments, conditionals, instructions, global booleans |
| **Ogham** | `.ogmbin` binary | Tag-hash state machine, Gameplay Tag Collections |
| **StoryTangl** | YAML → story graph | Entity graph + VM phase pipeline (7 phases) |
| **CtrlMovie** | Lua + timeline | Multi-track audio, subtitles, decisions, all frame-precise |

**跨行业共同模式**: 基于节点的创作 (typed ports) → 编译为平面 runtime bytecode → 加载时反序列化为 JSON → 内容步进 VM 执行 → 独立的 evaluation stack 和 output stream。

---

## 六、Fabula 知识图谱 — 最完整的数据模型

好莱坞 TV 制作使用的结构化叙事知识图谱:

```
Series → Season → Episode → Act → SceneBoundary → PlotBeat
```

### 规格

- **25 种节点类型**: Agent, Location, Object, Organization, Event...
- **44 种关系类型**
- **BDI 状态追踪**: Beliefs, Desires, Intentions — 每个角色每个时刻追踪

### 叙事连接边类型

| 边类型 | 含义 |
|--------|------|
| **CAUSAL** | A 导致 B |
| **FORESHADOWING** | A 预示 B |
| **THEMATIC_PARALLEL** | A 与 B 主题呼应 |
| **ESCALATION** | A 升级到 B |
| **CALLBACK** | 回拨 |
| **EMOTIONAL_ECHO** | 情绪回声 |

每个节点/边/BDI 状态字段携带指向**精确剧本行**的来源指针。

人物弧追踪: `AgentEpisodeProfile → AgentSeasonProfile → canonical Agent` (跨季弧线)。

---

## 七、中国"码良写作"故事线系统

独立时间维度 × 每条故事线。

### 情节节点类型

- **获得** (Acquisition)
- **失去** (Loss)
- **反转** (Reversal)
- **突破** (Breakthrough)

### 交叉线交汇类型

- **相遇** (Encounter)
- **情报交换** (Intel Exchange)
- **共同事件** (Shared Event)
- **线路合并** (Line Merge)

### 伏笔债务追踪

每个伏笔标记**预期揭示的章节范围**。未揭示的伏笔 = 欠债，需要在后续节点清算。

---

## 八、综合数据模型（跨行业共识）

```
Story
 ├─ Thread[]              (每条线: protagonist, want, need, theme, beatSheet)
 │   └─ Beat[]            (type: 15-beat types, pageRange, emotionalState)
 │        └─ Scene[]      (hitPoints, emotionalValence, emotionalSize,
 │                         emotionalMovement, tempoBPM)
 │             └─ Shot[]  (number, type, lens, movement, cast, duration,
 │                         storyboardFrame)
 │                  └─ Cue (startTC, endTC, theme, hitPoints[],
 │                          function: psychological|physical|technical)
 │
 └─ Connections[]         (typed: CAUSAL | FORESHADOWING | THEMATIC_PARALLEL |
                                    ESCALATION | CALLBACK | EMOTIONAL_ECHO)
```

---

## 九、竞品空白（我们的差异化空间）

| 能力 | 现状 | CodeNarrator |
|------|------|-------------|
| 并行时间线规划 | StoryBreak (文本导出) | **7 线并行 → 视频** |
| 结构化叙事节拍 | Throughline (单脊柱) | **每条线独立 beat sheet** |
| 知识图谱连续性 | StoryCore (ComfyUI 生图) | **代码讲解知识图谱** |
| BGM + 情绪协同 | AI-Cine-Studio (auto-duck) | **cue 标签系统 + 情绪四维参数** |
| 剧本 → 分镜 → 视频 | M Studio (1:1 映射) | **LLM 驱动的分镜生成** |

**没有任何一个竞品同时具备**: 并行时间线 + 结构化节拍 + 知识图谱 + BGM/情绪 + Presentation IR → 视频。

CodeNarrator 的独特空间: **教程/代码讲解 × 七线叙事引擎 × 全自动视频编译**。

---

## 十、对 CodeNarrator 七线系统的关键启发

| # | 启发 | 来源 | 实现方式 |
|---|------|------|---------|
| 1 | 多线 = 并行列 = 同时存在 → 可折叠为线性 | StoryBreak | 7 条线同属一个 ScriptNode |
| 2 | 每条线独立 beat sheet | Snyder | 主线/本线/支线各有自己的节奏点 |
| 3 | 伏笔 = 债 + 预期揭示范围 | 码良系统 | 支线字段加 `resolve_at_node` |
| 4 | BGM/情绪与叙事**同编**，不做后处理 | Spotting Session | 同一次 LLM 调用生成所有线 |
| 5 | 三层分离: Graph → VM → Output | Ink 架构 | Outline → SceneBuilder → ChapterHTML |
| 6 | 主题地图先于音符 | Caliendo | Persona 文件 + 主题词表先于脚本 |
| 7 | 情绪四维参数 | 好莱坞 | 每个节点: valence + size + movement + gesture |
| 8 | 知识图谱关系类型 | Fabula Graph | 节点间 CAUSAL/FORESHADOWING/ECHO 链接 |
| 9 | 规则集先于写作 | Nolan | Prompt 中注入结构约束 |
| 10 | 线程克隆 = 并行叙事 | Ink | 每条线 = 一个 thread |

---

## 十一、调研来源

1. [StoryBreak — Multi-Timeline Narrative Planning](https://storybreak.app)
2. [StoryCore-Engine — GraphRAG Narrative System](https://github.com/zedarvates/StoryCore-Engine)
3. [AI-Cine-Studio — Desktop IDE for AI Filmmaking](https://github.com/youkpan/AI-Cine-Studio)
4. [M Studio — Script-to-Storyboard in Unified Workspace](https://mstudio.ai)
5. [Pictory — Scene-Segmented Text-to-Video](https://pictory.ai)
6. [Descript — Document-as-Timeline Editor](https://descript.com)
7. [Throughline — Three-Row Card Narrative Planning](https://getthroughline.com)
8. [Scyn — Spatial Cause-Effect Narrative Mapping](https://scyn.app)
9. [Ink — Inkle Studios Narrative Scripting Language](https://github.com/inkle/ink)
10. [Yarn Spinner — Dialogue System for Games](https://yarnspinner.dev)
11. [Articy:draft — Professional Narrative Design](https://www.articy.com)
12. [CtrlMovie — Interactive Cinema Editor](https://ctrlmovie.com)
13. Linda Aronson — *The 21st Century Screenplay* (六种并行叙事形式)
14. Blake Snyder — *Save the Cat!* (15-beat 结构 + 多线程法)
15. Dan Harmon — Story Circle (8 步叙事圈)
16. Christopher Nolan — Rule-Set Method (几何结构约束法)
17. Christopher Caliendo — Thematic Architecture (主题架构法)
18. Fabula Knowledge Graph — TV Production Narrative Data Model
19. ProseCreator — 9-Layer Parallel Context Injection
20. Disco Elysium — Rhetorical Approach to Branching Narrative
21. ShotKraft / Studiovity — Professional Shot Listing Tools
22. PenShot / Showvi — Open-Source AI Video Pipelines
23. 码良写作 — Chinese Multi-Thread Storyline System
24. Exocolonist "Narrative Octopus" — 800+ Triggered Events System
25. Ogham Storyteller — Tag-Hash State Machine
