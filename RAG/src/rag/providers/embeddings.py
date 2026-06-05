"""Embedding provider implementations.

* :class:`GeminiEmbeddings` — default cloud backend (google-genai).
* :class:`OpenAIEmbeddings` — optional cloud backend.
* :class:`LocalEmbeddings` — sentence-transformers; needs torch, which is
  unavailable on Intel-mac/py3.13 (raises a clear :class:`BackendError`).

All clients are built lazily so providers can be constructed offline.
"""

from __future__ import annotations

from ..config import Settings
from ..errors import BackendError
from .base import EmbeddingProvider, call_with_retry

# Known output dimensions, so callers don't pay a probe embed to learn `dim`.
_KNOWN_DIMS = {
    "gemini-embedding-001": 3072,
    "text-embedding-004": 768,
    "text-embedding-3-small": 1536,
    "text-embedding-3-large": 3072,
    "BAAI/bge-small-en-v1.5": 384,
}


class GeminiEmbeddings(EmbeddingProvider):
    def __init__(self, settings: Settings):
        self._model = settings.embedding_model
        self._api_key = settings.google_api_key
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not self._api_key:
                raise BackendError(
                    "Gemini embeddings need GOOGLE_API_KEY. Set it in .env or the environment."
                )
            try:
                from google import genai
            except ImportError as exc:  # pragma: no cover - dependency installed by default
                raise BackendError("Install google-genai to use the Gemini backend.") from exc
            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def _embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        from google.genai import types

        client = self._get_client()
        try:
            resp = call_with_retry(lambda: client.models.embed_content(
                model=self._model,
                contents=texts,
                config=types.EmbedContentConfig(task_type=task_type),
            ))
        except Exception as exc:
            raise BackendError(f"Gemini embedding request failed: {exc}") from exc
        return [list(e.values) for e in resp.embeddings]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return self._embed(list(texts), "RETRIEVAL_DOCUMENT")

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "RETRIEVAL_QUERY")[0]

    @property
    def model_id(self) -> str:
        return self._model

    @property
    def dim(self) -> int:
        return _KNOWN_DIMS.get(self._model, 768)


class OpenAIEmbeddings(EmbeddingProvider):
    def __init__(self, settings: Settings):
        self._model = settings.embedding_model
        self._api_key = settings.openai_api_key
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not self._api_key:
                raise BackendError(
                    "OpenAI embeddings need OPENAI_API_KEY. Set it in .env or the environment."
                )
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise BackendError("Install openai to use the OpenAI backend (`pip install openai`).") from exc
            self._client = OpenAI(api_key=self._api_key)
        return self._client

    def _embed(self, texts: list[str]) -> list[list[float]]:
        client = self._get_client()
        try:
            resp = client.embeddings.create(model=self._model, input=texts)
        except Exception as exc:
            raise BackendError(f"OpenAI embedding request failed: {exc}") from exc
        return [d.embedding for d in resp.data]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return self._embed(list(texts))

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text])[0]

    @property
    def model_id(self) -> str:
        return self._model

    @property
    def dim(self) -> int:
        return _KNOWN_DIMS.get(self._model, 1536)


class LocalEmbeddings(EmbeddingProvider):
    def __init__(self, settings: Settings):
        self._model_name = settings.embedding_model
        self._model = None

    def _get_model(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise BackendError(
                    "Local embeddings need sentence-transformers (and torch), which is "
                    "unavailable on Intel-mac/py3.13. Use EMBEDDING_BACKEND=gemini or openai, "
                    "or install on a supported platform."
                ) from exc
            self._model = SentenceTransformer(self._model_name)
        return self._model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._get_model()
        return [v.tolist() for v in model.encode(list(texts), normalize_embeddings=True)]

    def embed_query(self, text: str) -> list[float]:
        model = self._get_model()
        return model.encode([text], normalize_embeddings=True)[0].tolist()

    @property
    def model_id(self) -> str:
        return self._model_name

    @property
    def dim(self) -> int:
        return _KNOWN_DIMS.get(self._model_name, 384)
