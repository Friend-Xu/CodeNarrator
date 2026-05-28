# CodeNarrator — AI Technical Presentation Compiler

将 GitHub 仓库自动转换为技术讲解演示文稿。

GitHub Repo URL → **Presentation IR** → HTML / Remotion / Reveal.js

## 快速开始

```bash
# 设置 API Key
export ANTHROPIC_API_KEY=sk-ant-...

# 编译 GitHub 仓库为 HTML 讲解页
python/python.exe -c "import sys; sys.path.insert(0, '.'); from src.cli import main; main()" -- compile https://github.com/user/repo --theme dark-tech

# 使用本地 Ollama（无需 API Key）
export LLM_PROVIDER=ollama
python/python.exe -c "import sys; sys.path.insert(0, '.'); from src.cli import main; main()" -- compile https://github.com/user/repo
```

输出：`output/presentation.html` 和 `output/presentation_ir.json`

## 受众模式

| 受众 | 说明 |
|------|------|
| `developer` | 从架构入手，关注模块关系 |
| `beginner` | 从快速开始入手，减少术语 |
| `researcher` | 从核心算法入手，重视理论依据 |
| `investor` | 从商业价值入手，关注差异化 |
| `product-demo` | 从使用场景入手，重视流程演示 |

```bash
... compile REPO_URL --audience beginner --language en
```

## LLM 后端

| Provider | 说明 | 环境变量 |
|----------|------|----------|
| `anthropic` | Claude API（默认） | `ANTHROPIC_API_KEY` |
| `agent_sdk` | Claude Agent SDK，支持 DeepSeek V4 代理 | `ANTHROPIC_API_KEY`, `ANTHROPIC_BASE_URL` |
| `ollama` | 本地 Ollama，无需 API Key | `OLLAMA_MODEL` |

## 架构

```
GitHub Repo URL
    ↓
Source Collector     → SourceBundle
    ↓
Repo Understanding   → ProjectUnderstanding   (LLM + heuristic fallback)
    ↓
Topic Planner        → Outline                (LLM + template fallback)
    ↓
Scene Builder        → Scene[]                (LLM + fallback scenes)
    ↓
IR Assembler         → PresentationIR
    ↓
HTML Renderer        → presentation.html
```

五层 LLM 约束：Pydantic 验证 → 代码硬验证 → 重试反馈 → 规划先行 → Fallback 降级

## Python API

```python
from src.pipeline import PipelineRunner, PipelineState

state = PipelineState(repo_url="https://github.com/user/repo", theme="dark-tech")
runner = PipelineRunner()
success, state = runner.run(state)
```

## 开发

```bash
# 运行测试（132 tests）
python/python.exe -m pytest tests/ -v

# 运行单个测试
python/python.exe -m pytest tests/test_models.py::TestResolveStyle -v

# 安装依赖
python/python.exe -m pip install <package> --target python/Lib/site-packages
```

## 环境

- Python 3.10.11 嵌入版（`python/` 目录，完全隔离）
- 需 `ANTHROPIC_API_KEY` 或本地 Ollama
