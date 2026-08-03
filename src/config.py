import json
import os
from pathlib import Path

CONFIG_DIR = Path(__file__).resolve().parent.parent / ".codenarrator"
CONFIG_PATH = CONFIG_DIR / "config.json"

_config_cache: dict | None = None


def load_config() -> dict:
    """Load config from ~/.codenarrator/config.json. Returns empty dict if not found."""
    global _config_cache
    if _config_cache is not None:
        return _config_cache
    if CONFIG_PATH.exists():
        try:
            _config_cache = json.loads(CONFIG_PATH.read_text("utf-8"))
        except (json.JSONDecodeError, OSError):
            _config_cache = {}
    else:
        _config_cache = {}
    return _config_cache


def reload_config() -> None:
    """Clear cache so next load_config() re-reads from disk."""
    global _config_cache
    _config_cache = None


def save_config(data: dict) -> None:
    """Write config to disk."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), "utf-8")
    reload_config()


def _get(key: str, env_var: str, default: str) -> str:
    """Resolve config value with priority: config file > env var > default.

    配置文件优先：GUI/CLI 均以 .codenarrator/config.json 为主入口，
    环境变量仅作后备（避免历史遗留的系统级环境变量覆盖用户配置）。
    """
    cfg = load_config()
    if key in cfg and cfg[key]:
        return cfg[key]
    env_val = os.environ.get(env_var)
    if env_val:
        return env_val
    return default


# 模块级配置常量（import 时即求值）
LLM_PROVIDER = _get("llm_provider", "LLM_PROVIDER", "deepseek")
ANTHROPIC_API_KEY = _get("anthropic_api_key", "ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = _get("anthropic_model", "ANTHROPIC_MODEL", "claude-sonnet-4-6")
ANTHROPIC_BASE_URL = _get("anthropic_base_url", "ANTHROPIC_BASE_URL", "")
DEEPSEEK_API_KEY = _get("deepseek_api_key", "DEEPSEEK_API_KEY", "")
DEEPSEEK_MODEL = _get("deepseek_model", "DEEPSEEK_MODEL", "deepseek-chat")
DEEPSEEK_BASE_URL = _get("deepseek_base_url", "DEEPSEEK_BASE_URL", "https://api.deepseek.com")
OLLAMA_MODEL = _get("ollama_model", "OLLAMA_MODEL", "qwen2.5:7b")
OLLAMA_BASE_URL = _get("ollama_base_url", "OLLAMA_BASE_URL", "http://localhost:11434")
# 模型分级路由：创意 pass（audit/规划/审查）与批量 pass（enricher）可分别覆盖
# 默认跟随 LLM_PROVIDER，不设置则行为不变
PLANNING_PROVIDER = _get("planning_provider", "PLANNING_PROVIDER", "")
BATCH_PROVIDER = _get("batch_provider", "BATCH_PROVIDER", "")
PLANNING_MODEL = _get("planning_model", "PLANNING_MODEL", "")
BATCH_MODEL = _get("batch_model", "BATCH_MODEL", "")
MAX_RETRIES = int(_get("max_retries", "COMPILER_MAX_RETRIES", "3"))
OUTPUT_DIR = _get("output_dir", "COMPILER_OUTPUT_DIR", "output")
