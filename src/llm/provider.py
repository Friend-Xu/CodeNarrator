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
    """Anthropic Messages API via httpx — same protocol as Claude Code.

    Uses synchronous httpx to /v1/messages, no asyncio event loop issues.
    Compatible with dsv4-cc-proxy-tray."""

    def __init__(self, api_key: Optional[str] = None, model: str = "claude-sonnet-4-6",
                 base_url: str = ""):
        self._api_key = api_key or ""
        self._model = model
        self._base_url = base_url or ""

    @property
    def provider_name(self) -> str:
        return f"anthropic_http/{self._model}"

    def chat(self, *, messages: list[dict], system: str, max_tokens: int = 4096) -> str:
        import httpx

        endpoint = f"{self._base_url.rstrip('/')}/v1/messages" if self._base_url else ""
        if not endpoint:
            endpoint = "https://api.anthropic.com/v1/messages"

        headers = {
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01",
        }
        if self._api_key:
            headers["x-api-key"] = self._api_key

        prompt_chars = sum(
            len(m.get("content", "")) if isinstance(m.get("content"), str) else 0
            for m in messages
        ) + len(system)
        prompt_kb = prompt_chars / 1024

        payload = {
            "model": self._model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": messages,
        }

        logger.info(f"LLM request: {prompt_kb:.0f}KB prompt → {endpoint}")
        try:
            # Bypass system proxy — the base_url is the proxy
            transport = httpx.HTTPTransport(proxy=None)
            with httpx.Client(transport=transport) as client:
                resp = client.post(endpoint, json=payload, headers=headers,
                                 timeout=httpx.Timeout(120, connect=10))
                resp.raise_for_status()
                data = resp.json()
                text_blocks = [b["text"] for b in data["content"] if b.get("type") == "text"]
                content = text_blocks[0] if text_blocks else data["content"][0].get("text", "{}")
                resp_kb = len(resp.content) / 1024
                logger.info(f"LLM response: {resp_kb:.0f}KB, {len(content)} chars")
                return content
        except Exception as e:
            logger.error(f"Anthropic API call failed: {e}")
            return "{}"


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
    """Factory: create the right provider from config or environment.

    Calls load_config() on every invocation so hot-reloaded settings take effect.
    """
    from src.config import load_config

    cfg = load_config()

    if provider_type is None:
        provider_type = cfg.get("llm_provider", "anthropic")

    if provider_type == "ollama":
        model = kwargs.pop("model", None) or cfg.get("ollama_model", "qwen2.5:7b")
        base_url = kwargs.pop("base_url", None) or cfg.get("ollama_base_url", "http://localhost:11434")
        return OllamaProvider(model=model, base_url=base_url)
    elif provider_type == "anthropic":
        api_key = kwargs.pop("api_key", None)
        model = kwargs.pop("model", None) or cfg.get("model", "claude-sonnet-4-6")
        return AnthropicProvider(api_key=api_key, model=model)
    elif provider_type == "agent_sdk":
        api_key = kwargs.pop("api_key", None) or cfg.get("api_key", "")
        model = kwargs.pop("model", None) or cfg.get("model", "claude-sonnet-4-6")
        base_url = kwargs.pop("base_url", None) or cfg.get("agent_sdk_base_url", "")
        return AgentSDKProvider(api_key=api_key, model=model, base_url=base_url)
    else:
        raise ConfigError(
            f"Unknown LLM_PROVIDER: {provider_type}. Use 'anthropic', 'ollama', or 'agent_sdk'.",
            key="LLM_PROVIDER",
        )
