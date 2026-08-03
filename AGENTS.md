# Repository Guidelines

## Project Structure & Module Organization

```
CodeNarrator/
├── src/
│   ├── core/             # Artifact Runtime（C-010 正式契约）+ IR 模型 + Scene IR（6 类 tagged union）
│   ├── services/         # Core Services：素材收集 / 大纲 3 版 / 脚本 / 场景规划（字段级影响映射）
│   ├── agent/            # MCP 工具集（propose→apply 两段式；Agent 编排取代 v1 流水线）
│   ├── renderers/        # Scene 渲染器（registry + templates + design tokens，HtmlRenderer）
│   ├── ui/               # server.py：FastAPI + SSE 事件桥（/api/state 投影、/api/tools、/api/events）
│   ├── modules/          # v1 模块（audio_pipeline / exporter 等，方案书第十一章 保留重构，M2 使用）
│   ├── llm/              # Provider 抽象（Anthropic / AgentSDK / Ollama）
│   ├── models/           # 旧数据模型（部分保留重构中）
│   ├── utils/            # 质量单点逻辑（防伪 / JSON 解析 / 指令护栏）
│   ├── prompts/          # LLM 提示词
│   ├── main.py           # 最小 CLI：verify（M1 端到端验收）
│   └── config.py         # 环境变量驱动配置
├── GUI/                  # React + Vite + TypeScript 前端（对接 src/ui/server.py）
├── docs/                 # 四层规格：方案书 v2.3 / UserWorkflow / Runtime-State / UI-Interaction
├── scripts/              # e2e_m1.py（M1 端到端验收：三指标 + Revision Cost）
├── tests/                # 228 tests
├── python/               # 嵌入版 Python 3.10.11（隔离运行时）
└── workspace/            # 运行时工作区（gitignore，不入库）
```

## Build, Test, and Development Commands

```bash
# 运行全部测试
python/python.exe -m pytest tests/ -q

# 单个测试文件
python/python.exe -m pytest tests/test_mcp_server.py -v

# M1 端到端验收（模板确定性模式，无需 API Key）
python/python.exe -c "import sys; sys.path.insert(0, '.'); from src.main import cli; cli()" -- verify

# M1 端到端验收（真实 LLM）
python/python.exe -c "import sys; sys.path.insert(0, '.'); from src.main import cli; cli()" -- verify --live

# 启动工作台后端（FastAPI + SSE，GUI build 产物挂载于 /）
CODENARRATOR_WORKSPACE="workspace/permission_modes" python/python.exe -m src.ui.server

# 前端构建（GUI/ 目录下）
cd GUI && npm run build

# 安装新依赖到嵌入版 Python
python/python.exe -m pip install <package> --target python/Lib/site-packages
```

## Architecture Overview (v2.3)

数据流：**素材 → 大纲（3 版提案 → 确认）→ 脚本 → 每步 Scene + 预览 → 修订（propose → apply）**，
全程经 MCP 工具集由 Agent 编排；GUI 通过 FastAPI + SSE 事件桥消费 Runtime 投影。

关键契约：
- **Artifact Runtime（C-010）**：字段无下划线；`generated_from` 携带版本 `{artifact, version}`；stale 纯计算（单跳语义），UI 不自行计算
- **投影原则**：UI 只读派生（`/api/state`），写操作只经工具动作接口（`/api/tools/<name>`）
- **两段式 Approval Transaction**：`propose_*` 不落盘 → `apply_*` 确认后 v+1
- **Revision Cost**：单步反馈只重生成该步下游（字段级影响映射：narration → scene/audio/subtitle）
- **Scene IR**：6 类 tagged union（statement/comparison/code/flow/timeline/summary），与 renderer 注册表对齐（生成的东西必须能渲染）

## Agent-Specific Instructions

- **嵌入版 Python**：一律用 `python/python.exe`，勿用系统 Python；一行命令需 `sys.path.insert(0, '.')`（嵌入版不含当前目录），测试靠 conftest.py
- **CLI 入口**：`src/main.py` 只有 `verify` 命令（v1 compile/review 已随 Phase 3 处置移除）
- **后端**：`src/ui/server.py` 启动 FastAPI（127.0.0.1:8000），GUI 数据层对接该地址
- **中文输出**：默认演示语言 zh-CN；LLM 提示词与 UI 标签以中文为主
- **E2E_TEMPLATE**：设置该环境变量 → e2e_m1 走模板确定性模式；不设 → 走真实 LLM（config 路由）
- **测试**：每个新 MCP 工具 / Service 配单测（参考 test_mcp_server.py / test_services_*），改动后跑全量
