"""Tests for LLM provider selection (LLM_PROVIDER: qwen | deepseek)."""

import pytest

from core.config import LLMConfig
from core.llm_client import QwenLLMClient


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for var in ("LLM_PROVIDER", "QWEN_API_KEY", "DEEPSEEK_API_KEY", "DEEPSEEK_MODEL"):
        monkeypatch.delenv(var, raising=False)


class TestLLMConfigProvider:
    def test_default_provider_is_qwen(self):
        cfg = LLMConfig(qwen_api_key="q-key", _env_file=None)
        assert cfg.llm_provider == "qwen"
        assert cfg.api_key == "q-key"
        assert cfg.model == cfg.qwen_model
        assert cfg.base_url == cfg.qwen_base_url
        assert cfg.max_tokens == cfg.qwen_max_tokens
        assert cfg.is_configured

    def test_deepseek_provider_from_env(self, monkeypatch):
        monkeypatch.setenv("LLM_PROVIDER", "deepseek")
        monkeypatch.setenv("DEEPSEEK_API_KEY", "d-key")
        cfg = LLMConfig(_env_file=None)
        assert cfg.api_key == "d-key"
        assert cfg.model == "deepseek-flash"
        assert cfg.base_url == "https://api.deepseek.com"
        assert cfg.max_tokens == 8000  # room for v4-pro reasoning before the answer
        assert cfg.is_configured

    def test_deepseek_model_override(self, monkeypatch):
        monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-v4-pro")
        cfg = LLMConfig(
            llm_provider="deepseek", deepseek_api_key="d-key", _env_file=None
        )
        assert cfg.model == "deepseek-v4-pro"

    def test_unconfigured_provider_ignores_other_key(self):
        cfg = LLMConfig(llm_provider="deepseek", qwen_api_key="q-key", _env_file=None)
        assert not cfg.is_configured

    def test_unknown_provider_raises(self):
        cfg = LLMConfig(llm_provider="gpt", _env_file=None)
        with pytest.raises(ValueError, match="Unknown LLM_PROVIDER"):
            _ = cfg.api_key


class TestClientUsesActiveProvider:
    def test_client_picks_deepseek_settings(self, monkeypatch):
        cfg = LLMConfig(
            llm_provider="deepseek", deepseek_api_key="d-key", _env_file=None
        )
        monkeypatch.setattr("core.llm_client.settings.llm", cfg)
        client = QwenLLMClient()
        assert client.api_key == "d-key"
        assert client.model == "deepseek-flash"
        assert client.base_url == "https://api.deepseek.com"
        assert client.is_configured
