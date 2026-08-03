"""LLM Provider — Anthropic SDK or OpenAI-compatible (DeepSeek direct)."""

import json
import anthropic
import httpx


class LLMProvider:
    """Unified LLM backend.

    api_format="anthropic" (default): Anthropic Messages API via SDK.
    api_format="openai":            OpenAI-compatible /v1/chat/completions (DeepSeek).
    """

    def __init__(self, api_key="", model="claude-sonnet-4-6", base_url="",
                 api_format="anthropic"):
        self._api_key = api_key
        self._model = model
        self._base_url = base_url
        self._api_format = api_format
        self._client = None

    @property
    def provider_name(self):
        return f"llm/{self._model}"

    def chat(self, *, messages, system, max_tokens=4096):
        if self._api_format == "openai":
            return self._chat_openai(messages, system, max_tokens)
        return self._chat_anthropic(messages, system, max_tokens)

    # ── Anthropic ───────────────────────────────────────────────

    @property
    def _get_client(self):
        if self._client is None:
            kwargs = {}
            if self._api_key:
                kwargs["api_key"] = self._api_key
            if self._base_url:
                kwargs["base_url"] = self._base_url
            self._client = anthropic.Anthropic(**kwargs)
        return self._client

    def _chat_anthropic(self, messages, system, max_tokens):
        resp = self._get_client.messages.create(
            model=self._model,
            max_tokens=max_tokens,
            system=system,
            messages=messages,
            timeout=180,
        )
        return self._extract_anthropic_text(resp)

    @staticmethod
    def _extract_anthropic_text(resp):
        text_blocks = [b.text for b in resp.content if b.type == "text"]
        if text_blocks:
            return text_blocks[0]
        thinking_blocks = [getattr(b, "thinking", "") for b in resp.content if b.type == "thinking"]
        return thinking_blocks[0] if thinking_blocks else "{}"

    # ── OpenAI / DeepSeek ───────────────────────────────────────

    def _chat_openai(self, messages, system, max_tokens):
        endpoint = (self._base_url or "https://api.deepseek.com").rstrip("/")
        url = f"{endpoint}/v1/chat/completions"
        merged = [{"role": "system", "content": system}] + list(messages)
        payload = {
            "model": self._model,
            "messages": merged,
            "max_tokens": max_tokens,
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._api_key}",
        }
        resp = httpx.post(url, json=payload, headers=headers, timeout=600)
        resp.raise_for_status()
        data = resp.json()
        msg = data["choices"][0]["message"]
        content = msg.get("content") or ""
        if not content:
            content = msg.get("reasoning_content") or ""
        return content
