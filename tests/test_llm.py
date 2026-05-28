"""Tests for LLM Provider abstraction layer."""

import json
import pytest
from unittest import mock

from src.llm.provider import (
    LLMProvider, AnthropicProvider, AgentSDKProvider, OllamaProvider, create_provider,
)
from src.models.errors import ConfigError


class TestLLMProvider:
    def test_is_abstract(self):
        with pytest.raises(TypeError):
            LLMProvider()


class TestAnthropicProvider:
    def test_provider_name(self):
        p = AnthropicProvider(api_key="sk-test", model="claude-test")
        assert p.provider_name == "anthropic/claude-test"

    def test_requires_api_key(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            p = AnthropicProvider(api_key="")
            with pytest.raises(ConfigError, match="ANTHROPIC_API_KEY"):
                _ = p.client

    def test_chat_calls_api(self):
        mock_client = mock.Mock()
        mock_resp = mock.Mock()
        mock_resp.content = [mock.Mock()]
        mock_resp.content[0].text = "Hello from Claude"
        mock_client.messages.create.return_value = mock_resp

        p = AnthropicProvider(api_key="sk-test")
        p._client = mock_client

        result = p.chat(
            messages=[{"role": "user", "content": "Hi"}],
            system="You are helpful.",
        )
        assert result == "Hello from Claude"
        mock_client.messages.create.assert_called_once()


class TestOllamaProvider:
    def test_provider_name(self):
        p = OllamaProvider(model="llama3:8b")
        assert p.provider_name == "ollama/llama3:8b"

    def test_chat_returns_content(self):
        mock_response = {
            "message": {"content": '{"title": "Test", "summary": "S", "problem": "P", "solution": "S"}'}
        }
        p = OllamaProvider(model="llama3:8b")

        with mock.patch("urllib.request.urlopen") as mock_open:
            mock_open.return_value.__enter__.return_value.read.return_value = (
                json.dumps(mock_response).encode("utf-8")
            )
            result = p.chat(
                messages=[{"role": "user", "content": "Analyze"}],
                system="You are an analyzer.",
            )
            assert "Test" in result

    def test_chat_connection_error(self):
        p = OllamaProvider(model="llama3:8b", base_url="http://localhost:99999")
        with pytest.raises(ConfigError, match="Cannot reach Ollama"):
            p.chat(messages=[{"role": "user", "content": "Hi"}], system="")


class TestCreateProvider:
    def test_default_anthropic(self):
        with mock.patch.dict("os.environ", {"ANTHROPIC_API_KEY": "sk-env"}, clear=True):
            p = create_provider()
            assert isinstance(p, AnthropicProvider)

    def test_explicit_ollama(self):
        p = create_provider(provider_type="ollama", model="test-model")
        assert isinstance(p, OllamaProvider)
        assert p.provider_name == "ollama/test-model"

    def test_explicit_anthropic(self):
        p = create_provider(provider_type="anthropic", api_key="sk-x")
        assert isinstance(p, AnthropicProvider)

    def test_unknown_provider(self):
        with pytest.raises(ConfigError, match="Unknown LLM_PROVIDER"):
            create_provider(provider_type="openai")

    def test_ollama_from_env(self):
        with mock.patch.dict("os.environ", {
            "LLM_PROVIDER": "ollama",
            "OLLAMA_MODEL": "codellama:7b",
        }, clear=True):
            p = create_provider()
            assert isinstance(p, OllamaProvider)
            assert p.provider_name == "ollama/codellama:7b"

    def test_agent_sdk(self):
        p = create_provider(provider_type="agent_sdk", api_key="sk-test")
        assert isinstance(p, AgentSDKProvider)

    def test_agent_sdk_from_env(self):
        with mock.patch.dict("os.environ", {
            "LLM_PROVIDER": "agent_sdk",
            "ANTHROPIC_API_KEY": "sk-env",
            "AGENT_SDK_MODEL": "claude-opus-4-7",
        }, clear=True):
            p = create_provider()
            assert isinstance(p, AgentSDKProvider)
            assert p.provider_name == "agent_sdk/claude-opus-4-7"


class TestAgentSDKProvider:
    def test_provider_name(self):
        p = AgentSDKProvider(model="claude-opus-4-7")
        assert p.provider_name == "agent_sdk/claude-opus-4-7"

    def test_default_model(self):
        p = AgentSDKProvider()
        assert p._model == "claude-sonnet-4-6"

    def test_base_url_default(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            p = AgentSDKProvider()
            assert p._base_url == ""

    def test_base_url_custom(self):
        p = AgentSDKProvider(base_url="http://localhost:16889")
        assert p._base_url == "http://localhost:16889"
