from types import SimpleNamespace

import pytest

from rag.config import load_settings
from rag.errors import BackendError
from rag.providers.base import build_embedding_provider
from rag.providers.embeddings import (
    GeminiEmbeddings,
    LocalEmbeddings,
    OpenAIEmbeddings,
)

_GEMINI_KEY = load_settings().google_api_key
requires_gemini = pytest.mark.skipif(not _GEMINI_KEY, reason="GOOGLE_API_KEY not set")


def test_factory_routes_to_correct_class():
    g = build_embedding_provider(load_settings(_env_file=None, embedding_backend="gemini"))
    o = build_embedding_provider(load_settings(_env_file=None, embedding_backend="openai"))
    l = build_embedding_provider(load_settings(_env_file=None, embedding_backend="local"))
    assert isinstance(g, GeminiEmbeddings)
    assert isinstance(o, OpenAIEmbeddings)
    assert isinstance(l, LocalEmbeddings)


def test_factory_unknown_backend_raises():
    fake = SimpleNamespace(embedding_backend="bogus", embedding_model="m")
    with pytest.raises(BackendError):
        build_embedding_provider(fake)


def test_gemini_missing_key_raises_on_use_not_construction():
    prov = GeminiEmbeddings(load_settings(_env_file=None, google_api_key=""))
    # Construction is offline/lazy; the error only surfaces on first embed.
    with pytest.raises(BackendError):
        prov.embed_query("hello")


def test_model_id_and_dim_for_default():
    prov = GeminiEmbeddings(load_settings(_env_file=None, embedding_model="text-embedding-004"))
    assert prov.model_id == "text-embedding-004"
    assert prov.dim == 768


@requires_gemini
@pytest.mark.integration
def test_gemini_embeds_real_vectors():
    prov = build_embedding_provider(load_settings(embedding_backend="gemini"))
    docs = prov.embed_documents(["leave policy", "harassment policy"])
    assert len(docs) == 2
    assert len(docs[0]) == len(docs[1]) == prov.dim
    q = prov.embed_query("how many leaves?")
    assert len(q) == prov.dim
