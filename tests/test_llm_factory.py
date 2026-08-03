"""Tests for LLM provider factory routing."""

import src.config as config
from src.llm.factory import (
    create_provider, create_planning_provider, create_batch_provider,
)


class TestCreateProvider:
    def test_deepseek_uses_openai_format(self, monkeypatch):
        monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "sk-test")
        monkeypatch.setattr(config, "DEEPSEEK_MODEL", "deepseek-chat")
        p = create_provider("deepseek")
        assert p._api_format == "openai"
        assert p._model == "deepseek-chat"

    def test_anthropic_uses_anthropic_format(self, monkeypatch):
        monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "sk-test")
        monkeypatch.setattr(config, "ANTHROPIC_MODEL", "claude-sonnet-4-6")
        p = create_provider("anthropic")
        assert p._api_format == "anthropic"
        assert p._model == "claude-sonnet-4-6"

    def test_unknown_provider_raises(self):
        try:
            create_provider("nope")
        except ValueError as e:
            assert "Unknown provider" in str(e)
        else:
            raise AssertionError("expected ValueError")


class TestRouting:
    def test_planning_follows_default_when_unset(self, monkeypatch):
        monkeypatch.setattr(config, "LLM_PROVIDER", "deepseek")
        monkeypatch.setattr(config, "PLANNING_PROVIDER", "")
        monkeypatch.setattr(config, "PLANNING_MODEL", "")
        p = create_planning_provider()
        assert p._api_format == "openai"

    def test_planning_override_provider_and_model(self, monkeypatch):
        monkeypatch.setattr(config, "LLM_PROVIDER", "deepseek")
        monkeypatch.setattr(config, "PLANNING_PROVIDER", "anthropic")
        monkeypatch.setattr(config, "PLANNING_MODEL", "claude-sonnet-4-6")
        monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "sk-test")
        p = create_planning_provider()
        assert p._api_format == "anthropic"
        assert p._model == "claude-sonnet-4-6"

    def test_planning_model_override_only(self, monkeypatch):
        monkeypatch.setattr(config, "LLM_PROVIDER", "deepseek")
        monkeypatch.setattr(config, "PLANNING_PROVIDER", "")
        monkeypatch.setattr(config, "PLANNING_MODEL", "deepseek-reasoner")
        monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "sk-test")
        p = create_planning_provider()
        assert p._api_format == "openai"
        assert p._model == "deepseek-reasoner"

    def test_batch_follows_default_when_unset(self, monkeypatch):
        monkeypatch.setattr(config, "LLM_PROVIDER", "deepseek")
        monkeypatch.setattr(config, "BATCH_PROVIDER", "")
        monkeypatch.setattr(config, "BATCH_MODEL", "")
        p = create_batch_provider()
        assert p._api_format == "openai"

    def test_batch_override(self, monkeypatch):
        monkeypatch.setattr(config, "LLM_PROVIDER", "deepseek")
        monkeypatch.setattr(config, "BATCH_PROVIDER", "deepseek")
        monkeypatch.setattr(config, "BATCH_MODEL", "deepseek-chat")
        monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "sk-test")
        p = create_batch_provider()
        assert p._model == "deepseek-chat"
