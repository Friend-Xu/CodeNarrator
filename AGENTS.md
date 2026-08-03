# Repository Guidelines

## Project Structure & Module Organization

```
CodeNarrator/
├── src/
│   ├── collector/        # Git clone + file extraction → SourceBundle
│   ├── understanding/    # LLM analysis + heuristic fallback
│   ├── planner/          # Audience-aware chapter generation
│   ├── builder/          # Scene construction with evidence
│   ├── ir/               # PresentationIR assembly + JSON export
│   ├── pipeline/         # State-machine pipeline orchestration
│   ├── adapters/html/    # HTML renderer (CSS vars + 4 themes)
│   ├── llm/              # Provider abstraction (Anthropic/AgentSDK/Ollama)
│   ├── models/           # Pydantic data classes (IR, scenes, errors)
│   ├── ui/               # PySide6 GUI (pages, widgets, workers)
│   ├── cli.py            # Click CLI entry point
│   └── config.py         # Env-var-driven configuration
├── tests/                # Pytest test suite
├── python/               # Embedded Python 3.10.11 runtime
├── scripts/              # Utility scripts
└── output/               # Default output directory
```

## Build, Test, and Development Commands

```bash
# Run all tests
python/python.exe -m pytest tests/ -v

# Run a single test file or test case
python/python.exe -m pytest tests/test_models.py -v
python/python.exe -m pytest tests/test_models.py::TestResolveStyle -v

# Filter tests by keyword
python/python.exe -m pytest tests/ -v -k "fallback"

# Compile a repo (CLI)
python/python.exe -c "import sys; sys.path.insert(0, '.'); from src.cli import main; main()" -- compile https://github.com/user/repo --theme dark-tech

# Install a new dependency into the embedded Python
python/python.exe -m pip install <package> --target python/Lib/site-packages
```

The embedded Python at `python/python.exe` is fully isolated from the system Python. All dependencies live inside `python/Lib/site-packages/`.

## Coding Style & Naming Conventions

- **Language**: Python 3.10.11. No `match`/`case` syntax.
- **Indentation**: 4 spaces. No tabs.
- **Naming**: `snake_case` for modules/functions/variables; `PascalCase` for classes; `UPPER_CASE` for module-level constants.
- **Docstrings**: Google-style on every public module, class, and function.
- **Imports**: Standard library → third-party → local (`src.*`). Explicit relative imports within `src/` packages.
- **Type hints**: Required on all public function signatures. Use `Optional`, `Union`, `dataclass` and Pydantic models.
- **No formatter/linter configured** yet — plan to add `ruff` or `black`.

## Testing Guidelines

- **Framework**: Pytest with `conftest.py` injecting the project root into `sys.path`.
- **Naming**: `test_<module>.py` files, `Test`-prefixed classes, `test_`-prefixed functions.
- **Coverage**: Target 80%+ line coverage. Focus on models, pipeline stages, and fallback paths.
- **Organization**: One test file per source package, each mapping to a single `src/` module.
- Run tests before every commit with `python/python.exe -m pytest tests/ -v`.

## Commit & Pull Request Guidelines

- **Commit format**: `type: description` — e.g. `feat: add PySide6 GUI`, `fix: handle empty repo`.
- **History**: Small, atomic commits following conventional commits.
- **PR descriptions**: Include a summary of changes, linked issues, and a checklist (tested, no regressions, docs updated).
- **Screenshots**: Required for UI changes (attach before/after images of the PySide6 interface).

## Configuration

All settings are driven by environment variables (see `src/config.py`):

| Variable | Default | Purpose |
|---|---|---|
| `LLM_PROVIDER` | `anthropic` | LLM backend (`anthropic`, `agent_sdk`, `ollama`) |
| `ANTHROPIC_API_KEY` | — | Required for Claude API / Agent SDK |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-6` | Model name |
| `OLLAMA_MODEL` | `qwen2.5:7b` | Local Ollama model |
| `COMPILER_MAX_RETRIES` | `3` | LLM call retry limit |
| `COMPILER_OUTPUT_DIR` | `output` | Output directory for compiled presentations |

## Architecture Overview

The data flow is: **GitHub URL → SourceBundle → ProjectUnderstanding → Outline → Scene[] → PresentationIR → HTML**.

Five-layer LLM constraint system: (1) Pydantic type validation, (2) code-layer hard checks, (3) retry feedback loop, (4) plan-before-output prompts, (5) heuristic/template fallback. This ensures valid outputs even when LLM calls fail.

## Agent-Specific Instructions

`AGENTS.md` is also read by AI coding agents working on this repo. Key notes:

- **Embedded Python**: Always use `python/python.exe` — never the system Python. The project root is not on `sys.path` by default; inject it via `sys.path.insert(0, '.')` in one-liners, or rely on `conftest.py` for tests.
- **CLI**: The Click CLI entry is `src/cli.py`. Use the one-liner pattern `python/python.exe -c "import sys; sys.path.insert(0, '.'); from src.cli import main; main()"` to invoke it.
- **Config**: Global config lives in `~/.codenarrator/config.json`. Manage it with `python/python.exe -c "..." -- config show` or `config set`.
- **GUI**: The PySide6 GUI starts via `启动UI.bat` or `python/python.exe -c "from src.ui.app import main; main()"`.
- **Chinese output**: The default presentation language is `zh-CN`. LLM prompts and UI labels are primarily Chinese.
- **Tests**: Source test files under `tests/` are `.py` files. Currently only `tests/__init__.py` exists on disk (compiled `.pyc` files remain from prior runs). When adding tests, create `tests/test_<module>.py` — `conftest.py` handles the path setup automatically.