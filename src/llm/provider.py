"""LLM Provider abstraction — pluggable backends for the pipeline.

Inspired by pitchkit's local-first approach (Ollama) and n8n's credential
decoupling from execution nodes.
"""

import json
import logging
from abc import ABC, abstractmethod
from typing import Optional

from src.models.errors import ConfigError

logger = logging.getLogger(__name__)


class LLMProvider(ABC):
    """Abstract LLM backend. Implementations handle auth, model routing, and API calls."""

    @abstractmethod
    def chat(self, *, messages: list[dict], system: str, max_tokens: int = 4096) -> str:
        """Send a chat request and return the text response."""
        ...

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Human-readable provider name for logging."""
        ...


class AnthropicProvider(LLMProvider):
    """Anthropic Claude API backend."""

    def __init__(self, api_key: Optional[str] = None, model: str = "claude-sonnet-4-6"):
        import os
        self._api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self._model = model
        self._client = None

    @property
    def provider_name(self) -> str:
        return f"anthropic/{self._model}"

    @property
    def client(self):
        if self._client is None:
            if not self._api_key:
                raise ConfigError(
                    "ANTHROPIC_API_KEY not set. Set the environment variable "
                    "or pass api_key to the provider.",
                    key="ANTHROPIC_API_KEY",
                )
            import anthropic
            self._client = anthropic.Anthropic(api_key=self._api_key)
        return self._client

    def chat(self, *, messages: list[dict], system: str, max_tokens: int = 4096) -> str:
        response = self.client.messages.create(
            model=self._model,
            max_tokens=max_tokens,
            system=system,
            messages=messages,
        )
        return response.content[0].text


class AgentSDKProvider(LLMProvider):
    """Claude Agent SDK backend — delegates to Claude Code's agent engine.

    Supports Anthropic API directly or via dsv4-cc-proxy-tray for DeepSeek V4.
    Set ANTHROPIC_BASE_URL=http://localhost:16889 to route through the proxy.
    """

    def __init__(self, api_key: Optional[str] = None, model: str = "claude-sonnet-4-6",
                 base_url: str = ""):
        import os
        self._api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self._model = model
        self._base_url = base_url or os.environ.get("ANTHROPIC_BASE_URL", "")

    @property
    def provider_name(self) -> str:
        return f"agent_sdk/{self._model}"

    def chat(self, *, messages: list[dict], system: str, max_tokens: int = 4096) -> str:
        import asyncio
        from claude_agent_sdk import query, ClaudeAgentOptions

        user_content = messages[-1]["content"] if messages else ""
        full_prompt = f"{system}\n\n---\n\n{user_content}"

        opts = ClaudeAgentOptions(
            allowed_tools=[],
            permission_mode="acceptEdits",
            max_turns=1,
        )
        if self._model:
            opts.model = self._model
        if self._base_url:
            opts.base_url = self._base_url

        result_text = ""

        async def _run():
            nonlocal result_text
            async for msg in query(prompt=full_prompt, options=opts):
                if hasattr(msg, "result"):
                    result_text = msg.result
                    return
            result_text = ""

        try:
            asyncio.run(_run())
        except RuntimeError as e:
            if "already running" in str(e):
                loop = asyncio.new_event_loop()
                loop.run_until_complete(_run())
                loop.close()
            else:
                raise

        return result_text or "{}"


class OllamaProvider(LLMProvider):
    """Local Ollama backend — no cloud API key needed."""

    def __init__(self, model: str = "qwen2.5:7b", base_url: str = "http://localhost:11434"):
        self._model = model
        self._base_url = base_url.rstrip("/")

    @property
    def provider_name(self) -> str:
        return f"ollama/{self._model}"

    def chat(self, *, messages: list[dict], system: str, max_tokens: int = 4096) -> str:
        import urllib.request
        import urllib.error

        merged = [{"role": "system", "content": system}] + messages

        payload = json.dumps({
            "model": self._model,
            "messages": merged,
            "stream": False,
            "options": {"num_predict": max_tokens},
        }).encode("utf-8")

        req = urllib.request.Request(
            f"{self._base_url}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
        )

        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["message"]["content"]
        except urllib.error.URLError as e:
            raise ConfigError(
                f"Cannot reach Ollama at {self._base_url}. Is Ollama running?",
                key="LLM_PROVIDER",
                cause=e,
            )
        except KeyError:
            raise ConfigError(
                f"Unexpected Ollama response format: model '{self._model}' may not be pulled.",
                key="LLM_MODEL",
            )


def create_provider(provider_type: Optional[str] = None, **kwargs) -> LLMProvider:
    """Factory: create the right provider from config or environment."""
    import os

    if provider_type is None:
        provider_type = os.environ.get("LLM_PROVIDER", "anthropic")

    if provider_type == "ollama":
        model = kwargs.pop("model", None) or os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")
        base_url = kwargs.pop("base_url", None) or os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
        return OllamaProvider(model=model, base_url=base_url)
    elif provider_type == "anthropic":
        api_key = kwargs.pop("api_key", None)
        model = kwargs.pop("model", None) or os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")
        return AnthropicProvider(api_key=api_key, model=model)
    elif provider_type == "agent_sdk":
        api_key = kwargs.pop("api_key", None)
        model = kwargs.pop("model", None) or os.environ.get("AGENT_SDK_MODEL", "claude-sonnet-4-6")
        base_url = kwargs.pop("base_url", None) or os.environ.get("ANTHROPIC_BASE_URL", "")
        return AgentSDKProvider(api_key=api_key, model=model, base_url=base_url)
    else:
        raise ConfigError(
            f"Unknown LLM_PROVIDER: {provider_type}. Use 'anthropic', 'ollama', or 'agent_sdk'.",
            key="LLM_PROVIDER",
        )
