"""Anthropic Claude API backend."""

from src.llm.base import LLMProvider
from src.models.errors import ConfigError

class AnthropicProvider(LLMProvider):
    def __init__(self, api_key=None, model="claude-sonnet-4-6"):
        import os
        self._api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self._model = model
        self._client = None

    @property
    def provider_name(self):
        return f"anthropic/{self._model}"

    @property
    def client(self):
        if self._client is None:
            if not self._api_key:
                raise ConfigError("ANTHROPIC_API_KEY not set", key="ANTHROPIC_API_KEY")
            import anthropic
            self._client = anthropic.Anthropic(api_key=self._api_key)
        return self._client

    def chat(self, *, messages, system, max_tokens=4096):
        resp = self.client.messages.create(
            model=self._model, max_tokens=max_tokens,
            system=system, messages=messages)
        return resp.content[0].text
