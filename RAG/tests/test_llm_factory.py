from types import SimpleNamespace

import pytest

from rag.config import load_settings
from rag.errors import BackendError
from rag.providers.base import build_llm_provider
from rag.providers.llm import AnthropicLLM, GeminiLLM, GroqLLM, OllamaLLM, OpenAILLM


def _s(**kw):
    return load_settings(_env_file=None, **kw)


def test_factory_routes_to_correct_class():
    assert isinstance(build_llm_provider(_s(llm_backend="gemini")), GeminiLLM)
    assert isinstance(build_llm_provider(_s(llm_backend="openai")), OpenAILLM)
    assert isinstance(build_llm_provider(_s(llm_backend="anthropic")), AnthropicLLM)
    assert isinstance(build_llm_provider(_s(llm_backend="ollama")), OllamaLLM)
    assert isinstance(build_llm_provider(_s(llm_backend="groq")), GroqLLM)


def test_factory_unknown_backend_raises():
    fake = SimpleNamespace(llm_backend="bogus", llm_model="m")
    with pytest.raises(BackendError):
        build_llm_provider(fake)


def test_missing_key_raises_on_generate_not_construction():
    prov = GeminiLLM(_s(llm_backend="gemini", google_api_key=""))
    with pytest.raises(BackendError):
        prov.generate("system", "user")


def test_groq_missing_key_raises_on_generate():
    prov = GroqLLM(_s(llm_backend="groq", groq_api_key=""))
    with pytest.raises(BackendError):
        prov.generate("system", "user")


def test_model_id_exposed():
    assert build_llm_provider(_s(llm_backend="gemini", llm_model="gemini-2.0-flash")).model_id == "gemini-2.0-flash"
