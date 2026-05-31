"""Agent SDK backend via httpx — compatible with dsv4-cc-proxy."""

from src.llm.base import LLMProvider

class AgentSDKProvider(LLMProvider):
    def __init__(self, api_key=None, model="claude-sonnet-4-6", base_url=""):
        self._api_key = api_key or ""
        self._model = model
        self._base_url = base_url or ""

    @property
    def provider_name(self):
        return f"anthropic_http/{self._model}"

    def chat(self, *, messages, system, max_tokens=4096):
        import httpx
        endpoint = self._base_url or "https://api.anthropic.com/v1/messages"
        if not endpoint.endswith("/v1/messages"):
            endpoint = f"{endpoint.rstrip('/')}/v1/messages"
        headers = {"Content-Type": "application/json", "anthropic-version": "2023-06-01"}
        if self._api_key:
            headers["x-api-key"] = self._api_key
        # DeepSeek V4 uses thinking mode by default; bump max_tokens to leave room for response
        payload = {"model": self._model, "max_tokens": max_tokens, "system": system, "messages": messages}
        transport = httpx.HTTPTransport(proxy=None)
        with httpx.Client(transport=transport) as client:
            resp = client.post(endpoint, json=payload, headers=headers, timeout=httpx.Timeout(120, connect=10))
            resp.raise_for_status()
            data = resp.json()
            # Extract text blocks (standard) or thinking blocks (DeepSeek V4)
            text_blocks = [b["text"] for b in data.get("content", []) if b.get("type") == "text"]
            if not text_blocks:
                # DeepSeek V4 puts reply in thinking blocks when max_tokens runs out
                text_blocks = [b.get("thinking", "") for b in data.get("content", []) if b.get("type") == "thinking"]
            return text_blocks[0] if text_blocks else "{}"
