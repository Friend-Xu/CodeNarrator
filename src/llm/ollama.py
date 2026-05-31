"""Ollama local backend — no cloud API key needed."""

import json, urllib.request, urllib.error
from src.llm.base import LLMProvider
from src.models.errors import ConfigError

class OllamaProvider(LLMProvider):
    def __init__(self, model="qwen2.5:7b", base_url="http://localhost:11434"):
        self._model = model
        self._base_url = base_url.rstrip("/")

    @property
    def provider_name(self):
        return f"ollama/{self._model}"

    def chat(self, *, messages, system, max_tokens=4096):
        merged = [{"role": "system", "content": system}] + messages
        payload = json.dumps({"model": self._model, "messages": merged, "stream": False, "options": {"num_predict": max_tokens}}).encode()
        req = urllib.request.Request(f"{self._base_url}/api/chat", data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.loads(resp.read().decode())["message"]["content"]
        except urllib.error.URLError as e:
            raise ConfigError(f"Cannot reach Ollama at {self._base_url}", key="LLM_PROVIDER", cause=e)
