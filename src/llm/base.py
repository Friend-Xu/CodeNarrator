"""LLM Provider abstract base."""

from abc import ABC, abstractmethod

class LLMProvider(ABC):
    @abstractmethod
    def chat(self, *, messages: list[dict], system: str, max_tokens: int = 4096) -> str:
        ...

    @property
    @abstractmethod
    def provider_name(self) -> str:
        ...
