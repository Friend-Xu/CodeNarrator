"""LLM Provider factory."""

from src.llm.anthropic import AnthropicProvider
from src.llm.agent_sdk import AgentSDKProvider
from src.llm.ollama import OllamaProvider
from src.models.errors import ConfigError

def create_provider(provider_type="anthropic", **kwargs):
    from src.config import load_config
    cfg = load_config()
    if provider_type == "ollama":
        return OllamaProvider(
            model=kwargs.get("model") or cfg.get("ollama_model", "qwen2.5:7b"),
            base_url=kwargs.get("base_url") or cfg.get("ollama_base_url", "http://localhost:11434"))
    elif provider_type == "anthropic":
        return AnthropicProvider(
            api_key=kwargs.get("api_key"),
            model=kwargs.get("model") or cfg.get("model", "claude-sonnet-4-6"))
    elif provider_type == "agent_sdk":
        return AgentSDKProvider(
            api_key=kwargs.get("api_key") or cfg.get("api_key", ""),
            model=kwargs.get("model") or cfg.get("model", "claude-sonnet-4-6"),
            base_url=kwargs.get("base_url") or cfg.get("agent_sdk_base_url", ""))
    else:
        raise ConfigError(f"Unknown LLM_PROVIDER: '{provider_type}'", key="LLM_PROVIDER")
