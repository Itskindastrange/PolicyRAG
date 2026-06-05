import pytest

from rag.config import (
    EmbeddingBackend,
    LLMBackend,
    Settings,
    load_settings,
)
from rag.errors import ConfigError


def test_defaults_load_gemini_backends():
    s = load_settings(_env_file=None)
    assert s.embedding_backend is EmbeddingBackend.GEMINI
    assert s.llm_backend is LLMBackend.GEMINI
    assert s.top_k == 6
    assert s.min_relevance == 0.30
    assert s.rerank is False


def test_invalid_backend_raises_config_error():
    with pytest.raises(ConfigError):
        load_settings(_env_file=None, embedding_backend="bogus")


def test_validate_runtime_raises_when_cloud_key_missing():
    s = load_settings(
        _env_file=None,
        embedding_backend="gemini",
        llm_backend="gemini",
        google_api_key="",
    )
    with pytest.raises(ConfigError):
        s.validate_runtime()


def test_validate_runtime_ok_for_keyless_backends():
    s = load_settings(
        _env_file=None,
        embedding_backend="local",
        llm_backend="ollama",
        google_api_key="",
        openai_api_key="",
        anthropic_api_key="",
    )
    # local embeddings + ollama need no API key — must not raise.
    s.validate_runtime()


def test_validate_runtime_ok_when_selected_backend_key_present():
    s = load_settings(
        _env_file=None,
        embedding_backend="openai",
        llm_backend="anthropic",
        openai_api_key="sk-test",
        anthropic_api_key="sk-ant-test",
    )
    s.validate_runtime()


def test_returns_settings_instance():
    assert isinstance(load_settings(_env_file=None), Settings)
