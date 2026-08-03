# CodeNarrator 架构文档

> 教程到视频 — AI 技术讲解编译器  
> 输入 Markdown/URL → 输出讲解视频 (mp4)

---

## 一、整体管线

```
Markdown / URL
 │
 ├─[1] normalize ................ 提取纯文本 → source.md + 元数据
 ├─[2] content_audit ............ 分析内容特征（技术深度、代码密度…）
 ├─[3] plan_axes ................ LLM 规划叙事轴 + 生成旁白文章 → script.json
 ├─[4] compile_storyboard ....... 旁白映射到每步 + 步合并（124→45）→ scene_plan.json
 ├─[5] enrich_content ........... LLM 为每步选视觉设备 + 引擎渲染 HTML
 ├─[6] generate_chapters ........ 组装每章独立 HTML（1920×1080 + GSAP 动画）
 ├─[7] generate_audio ........... EdgeTTS 逐句合成中文语音 → MP3
 ├─[8] render_video ............. Playwright 录屏 + ffmpeg 合成 → final.mp4
 └─[9] validate ................. 质量门禁（slideshow risk 评分）
```

每个阶段可独立重跑，支持断点续跑（resume 模式）。

---

## 二、核心概念

### 2.1 叙事 IR（Presentation IR）

所有中间数据都是结构化 JSON，由 Pydantic 模型约束：

| 文件 | 对应模型 | 内容 |
|------|---------|------|
| `planning/script.json` | `Script` | 全文旁白，每段有 `id` + `text` |
| `planning/outline.json` | `Outline` | 章节结构 + `info_pool`（知识点素材） |
| `planning/project_ir.json` | `ProjectIR` | 叙事轴心、钩子/回报点 |
| `scenes/scene_plan.json` | `ScenePlan` | 每章每步的 `narration_ref` + 类型提示 |
| `scenes/enriched_scenes.json` | — | 每步的视觉设备声明 + 渲染后的 HTML |

### 2.2 旁白与画面的分离

**旁白（文章）**由 `plan_axes` 阶段生成，存在 `script.json`。这是"会说什么"。

**画面**由 `enrich_content` 阶段决定每步用什么设备展示，这是"屏幕上显示什么"。画面标题可以与旁白不同——旁白丰满，画面精炼。

一个旁白段落可以被多步共享（比如一段旁白配两帧画面），由 `compile_storyboard` 建立映射。

---

## 三、视觉设备系统

共 10 种设备类型，LLM 为每步选择一个，填入数据字段。引擎负责渲染 HTML。

| 设备 | 用途 | 示例 |
|------|------|------|
| **hook** | 开场钩子（痛点/反问/惊人数字） | "每次改文件都要确认三遍？" |
| **statement** | 单个观点陈述 | "Auto 模式是效率与安全的平衡点" |
| **code** | 代码片段，高亮关键行 | `claude --dangerously-skip-permissions` |
| **diagram** | 流程/架构，节点依次点亮 | 3 层分类器的数据流 |
| **compare** | 左右对比（旧 vs 新、问题 vs 答案） | 改前配置 ↔ 改后配置 |
| **list** | 并列要点，逐条淡入 | "6 种模式的速查表" |
| **stat** | 大字数字，从 0 滚到目标值 | "**6** 种权限模式" |
| **steps** | 步骤流程，当前步高亮 | 配置操作的第 1/2/3 步 |
| **payoff** | 章节总结，逐条弹出 | "这一章你学到了..." |
| **screenshot** | 截图占位（后期填入） | Claude Code 设置界面 |

### 3.1 设备定义

每个设备是 Pydantic 模型，有 `render()` 方法输出带 `data-gsap` 属性的 HTML：

```python
# src/models/visual_device.py
class HookDevice(BaseModel):
    device_type: Literal["hook"] = "hook"
    headline: str          # 大标题
    hook_type: Literal["pain_point", "surprising", "stat", "question"]
    body: str
    accent_words: list[str]  # 关键词脉冲高亮

    def render(self, step_title: str = "") -> str:
        # 输出 <div class="step-title" data-gsap="fade-up">...
```

### 3.2 动画桥接

`<script>` 写入 `innerHTML` 不会执行。所以设备 HTML 用 `data-gsap` 属性声明动画意图，`renderStep()` 设置 innerHTML 后扫描 `[data-gsap]` 元素，用 GSAP timeline 执行对应动画：

```javascript
// 在 generator.py 的 HTML 模板中
var animEls = main.querySelectorAll('[data-gsap]');
for (var el of animEls) {
    var anim = el.getAttribute('data-gsap');
    if (anim === 'counter') { /* 数字滚动 */ }
    else if (anim === 'fade-up') { /* 底部淡入 */ }
    else if (anim === 'node-appear') { /* 节点弹出 */ }
    // ... 11 种动画
}
```

---

## 四、HTML 章节页

每章生成一个独立 HTML 文件（`chapters/ch_XX/index.html`），规范：

- **画布**: 1920×1080px 固定尺寸
- **CSS 变量**驱动的 6 套主题（dark-tech / light-minimal / academic / corporate / gentleman / apple-minimal）
- **GSAP 3** + **Highlight.js** CDN 加载
- 脚部显示 step 指示点 + 当前旁白文本 + 计数器
- 键盘翻页：`→`/`Space` 前进，`←` 后退

### 4.1 自动播放模式

导出视频时注入 `?autoplay=1` 参数：

1. 加载章节音频 `<audio>` + 内嵌 VTT（blob URL 绕开 `file://` 限制）
2. `textTrack.cuechange` 事件驱动 `renderStep(target)` 
3. GSAP timeline 执行入场 + 设备动画
4. 音频结束 → `_allStepsDone = true` → Playwright 停止录制

---

## 五、音频管线

```
EdgeTTS (edge_tts 库，免费)
    │
    ├─ 逐 narration 合成 → ch_XX_sYY.mp3
    ├─ 捕获 SentenceBoundary 时间戳 → narration_timing.json
    │
    ├─ 每章：MP3 拼接 + 静音间隔 (200ms) + 标题静音 (1000ms)
    │   → ch_XX_full.mp3
    │
    └─ 生成 WebVTT：step_index → 时间区间映射
        → chapters/ch_XX/timeline.vtt
```

### 5.1 重要常量

| 常量 | 值 | 说明 |
|------|---|------|
| `MIN_STEP_MS` | 1500 | 每步最低显示时间 |
| `GAP_MS` | 200 | 旁白段落间静音间隔 |
| `TITLE_SILENCE_MS` | 1000 | 标题卡停留时间 |

---

## 六、视频导出链路

```
每章 HTML + ?autoplay=1
    │
    ├─ Playwright Chromium 打开（--autoplay-policy=no-user-gesture-required）
    ├─ 等待 _allStepsDone === true（最长 total_ms + 8s）
    ├─ recordVideo → page@xxx.webm
    │
    ├─ ffprobe 取音频精确时长
    ├─ ffmpeg: webm(video) + ch_XX_full.mp3(audio) → ch_XX.mp4
    │
    └─ ffmpeg concat 8 章 mp4 → renders/final/final.mp4
```

---

## 七、LLM 调用架构

```
src/llm/
├── llm.py      # LLMProvider — 统一接口
│               #   api_format="openai"  → DeepSeek (直连)
│               #   api_format="anthropic" → Claude API (SDK)
└── factory.py  # create_provider() — 从 config 读取 key/model
```

**配置优先级**: 环境变量 > `.codenarrator/config.json` > 代码默认值

**当前配置**: DeepSeek 直连，key 来自 Windows 系统环境变量 `DEEPSEEK_API_KEY`

---

## 八、目录结构

```
CodeNarrator/
├── src/
│   ├── models/               # Pydantic 数据模型
│   │   ├── visual_device.py  # 10 种视觉设备 + render()
│   │   ├── scene.py          # ScenePlan / Chapter / Step
│   │   ├── outline.py        # Outline / Chapter / InfoPool
│   │   ├── script.py         # Script / Section / Narration
│   │   └── narrative_ir.py   # ProjectIR（叙事轴心）
│   │
│   ├── llm/                  # LLM Provider
│   │   ├── llm.py            # LLMProvider 类
│   │   └── factory.py        # 工厂函数
│   │
│   ├── pipeline/             # 管线引擎
│   │   ├── runner.py         # PipelineRunner 状态机
│   │   └── state_manager.py  # 阶段持久化（JSON）
│   │
│   ├── modules/
│   │   ├── input_normalizer/   # 阶段 1: 输入标准化
│   │   ├── axis_planner/       # 阶段 2-3: 叙事轴 + 旁白
│   │   ├── storyboard_compiler/# 阶段 4: 步映射
│   │   ├── content_enricher/   # 阶段 5: 设备选择 + LLM 调用
│   │   ├── device_renderer/    # 设备声明 → HTML（thin wrapper）
│   │   ├── chapter_generator/  # 阶段 6: HTML 组装 + CSS + GSAP
│   │   ├── audio_pipeline/     # 阶段 7: EdgeTTS 合成
│   │   └── render_export/      # 阶段 8: Playwright + ffmpeg
│   │
│   ├── prompts/              # LLM 提示词
│   │   ├── axis_planner.md
│   │   ├── enricher.md       # 设备选择规则 + 输出格式
│   │   └── pass_hook_injector.md
│   │
│   ├── ui/                   # Qt GUI（可选，非管线必需）
│   ├── config.py             # 全局配置
│   └── cli.py                # 命令行入口
│
├── tests/                    # 78 个 pytest 测试
├── python/                   # Python 3.10 嵌入版（独立环境）
├── .codenarrator/            # 项目级配置（不污染系统）
│   └── config.json
└── workspace/                # 输出目录
    └── <项目名>/
        ├── source/
        ├── planning/
        ├── scenes/
        ├── chapters/
        ├── audio/
        └── renders/final/final.mp4
```

---

## 九、故障恢复

管线支持 **resume 模式**：每个阶段完成后写入 `workspace_state.json`，下次运行时自动跳过已完成阶段。阶段输出文件存在即视为完成。

```bash
# 命令行用法
python/python.exe -c "import sys; sys.path.insert(0, '.'); from src.cli import main; main()" \
    -- compile <URL或文件路径> --theme gentleman

# 跳过早期阶段（调试后续阶段）
python/python.exe -c "..." -- compile <路径> --skip-collect --skip-understanding
```

---

## 十、关键数字

| 指标 | 值 |
|------|---|
| 测试数 | 78（全通过） |
| 管线阶段 | 9 |
| 设备类型 | 10 |
| CSS 主题 | 6 |
| GSAP 动画 | 11 种 |
| 步数（当前 workspace） | 45 步 / 8 章 |
| 步合并率 | -67%（124→45） |
| LLM 后端 | DeepSeek（OpenAI 兼容格式） |
| 输出 | 1920×1080 mp4 |
