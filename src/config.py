import os

# LLM Provider — "anthropic" or "ollama" or "agent_sdk"
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "anthropic")

# Anthropic API (used when LLM_PROVIDER=anthropic)
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")

# Agent SDK (used when LLM_PROVIDER=agent_sdk)
AGENT_SDK_MODEL = os.environ.get("AGENT_SDK_MODEL", "claude-sonnet-4-6")
AGENT_SDK_BASE_URL = os.environ.get("ANTHROPIC_BASE_URL", "")

# Ollama (used when LLM_PROVIDER=ollama)
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")

# Limits
MAX_RETRIES = int(os.environ.get("COMPILER_MAX_RETRIES", "3"))

# Output
OUTPUT_DIR = os.environ.get("COMPILER_OUTPUT_DIR", "output")
