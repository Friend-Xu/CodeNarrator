"""LLM Provider factory."""

from src.llm.llm import LLMProvider


def create_provider(provider_type="anthropic", **kwargs):
    from src.config import load_config
    cfg = load_config()
    ak = kwargs.get("api_key") or cfg.get("api_key", "")
    model = kwargs.get("model") or cfg.get("model", "claude-sonnet-4-6")
    base_url = kwargs.get("base_url") or cfg.get("agent_sdk_base_url", "")

    if provider_type in ("deepseek",):
        return LLMProvider(
            api_key=ak or cfg.get("deepseek_api_key", ""),
            model=model or cfg.get("deepseek_model", "deepseek-chat"),
            base_url=base_url or cfg.get("deepseek_base_url", "https://api.deepseek.com"),
            api_format="openai",
        )

    return LLMProvider(api_key=ak, model=model, base_url=base_url)
