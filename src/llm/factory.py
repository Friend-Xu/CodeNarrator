"""LLM Provider factory.

config 值在运行时读取（而非模块级常量绑定），保证 GUI 修改
config.json 并 reload_config() 后立即生效。
"""

from src.llm.llm import LLMProvider


def create_provider(provider_type="deepseek", **kwargs):
    import src.config as config

    if provider_type == "deepseek":
        return LLMProvider(
            api_key=kwargs.get("api_key") or config.DEEPSEEK_API_KEY,
            model=kwargs.get("model") or config.DEEPSEEK_MODEL,
            base_url=kwargs.get("base_url") or config.DEEPSEEK_BASE_URL,
            api_format="openai",
        )

    if provider_type == "anthropic":
        return LLMProvider(
            api_key=kwargs.get("api_key") or config.ANTHROPIC_API_KEY,
            model=kwargs.get("model") or config.ANTHROPIC_MODEL,
            base_url=kwargs.get("base_url") or config.ANTHROPIC_BASE_URL,
        )

    if provider_type == "ollama":
        return LLMProvider(
            api_key=kwargs.get("api_key") or "ollama",
            model=kwargs.get("model") or config.OLLAMA_MODEL,
            base_url=kwargs.get("base_url") or config.OLLAMA_BASE_URL,
            api_format="openai",
        )

    raise ValueError(f"Unknown provider type: {provider_type}")


def create_planning_provider(**kwargs):
    """创意/规划 pass 的 provider：PLANNING_PROVIDER/PLANNING_MODEL 可覆盖。

    用于 audit、章节拆分、钩子注入、分镜规划、内容审查等质量敏感环节。
    默认跟随 LLM_PROVIDER，不配置则行为不变。
    """
    import src.config as config

    ptype = config.PLANNING_PROVIDER or config.LLM_PROVIDER
    if config.PLANNING_MODEL and "model" not in kwargs:
        kwargs["model"] = config.PLANNING_MODEL
    return create_provider(ptype, **kwargs)


def create_batch_provider(**kwargs):
    """批量生成 pass 的 provider：BATCH_PROVIDER/BATCH_MODEL 可覆盖。

    用于 enricher 逐章批量生成等 token 消耗大的环节。
    默认跟随 LLM_PROVIDER，不配置则行为不变。
    """
    import src.config as config

    ptype = config.BATCH_PROVIDER or config.LLM_PROVIDER
    if config.BATCH_MODEL and "model" not in kwargs:
        kwargs["model"] = config.BATCH_MODEL
    return create_provider(ptype, **kwargs)
