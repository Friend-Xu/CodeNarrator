import json
import os
from pathlib import Path

CONFIG_DIR = Path.home() / ".codenarrator"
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
    """Resolve config value with priority: env var > config file > default."""
    env_val = os.environ.get(env_var)
    if env_val:
        return env_val
    cfg = load_config()
    if key in cfg:
        return cfg[key]
    return default


# 模块级配置常量（import 时即求值）
LLM_PROVIDER = _get("llm_provider", "LLM_PROVIDER", "anthropic")
ANTHROPIC_API_KEY = _get("api_key", "ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = _get("model", "ANTHROPIC_MODEL", "claude-sonnet-4-6")
AGENT_SDK_MODEL = _get("model", "AGENT_SDK_MODEL", "claude-sonnet-4-6")
AGENT_SDK_BASE_URL = _get("agent_sdk_base_url", "ANTHROPIC_BASE_URL", "")
DEEPSEEK_API_KEY = _get("deepseek_api_key", "DEEPSEEK_API_KEY", "")
DEEPSEEK_MODEL = _get("deepseek_model", "DEEPSEEK_MODEL", "deepseek-chat")
DEEPSEEK_BASE_URL = _get("deepseek_base_url", "DEEPSEEK_BASE_URL", "https://api.deepseek.com")
OLLAMA_MODEL = _get("ollama_model", "OLLAMA_MODEL", "qwen2.5:7b")
OLLAMA_BASE_URL = _get("ollama_base_url", "OLLAMA_BASE_URL", "http://localhost:11434")
MAX_RETRIES = int(_get("max_retries", "COMPILER_MAX_RETRIES", "3"))
OUTPUT_DIR = _get("output_dir", "COMPILER_OUTPUT_DIR", "output")
