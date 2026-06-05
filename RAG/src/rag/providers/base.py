"""Provider abstractions and factories.

Embeddings and LLMs are pluggable: the concrete backend is chosen by
configuration and built through :func:`build_embedding_provider` /
:func:`build_llm_provider`. Concrete classes live in sibling modules and are
imported lazily inside the factories to avoid import cycles and to keep
optional SDKs out of the import path until actually selected.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod

from ..config import EmbeddingBackend, LLMBackend, Settings
from ..errors import BackendError


def call_with_retry(fn, *, retries: int = 4, base_delay: float = 8.0):
    """Call ``fn`` with exponential backoff on transient rate-limit (429) errors.

    Daily/project quota exhaustion ("limit: 0" or a hard per-day cap) fails
    immediately — retrying cannot recover it. Per-minute throttling is retried
    with exponential backoff.
    """
    for attempt in range(retries + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - inspect message to classify
            text = str(exc)
            is_rate_limit = "429" in text or "RESOURCE_EXHAUSTED" in text
            # Daily/project quota: "limit: 0" or "PerDay" in the quota id.
            is_daily = "limit: 0" in text or "PerDay" in text or "per_day" in text.lower()
            if is_rate_limit and is_daily:
                raise  # no point retrying; propagate immediately
            if attempt < retries and is_rate_limit:
                time.sleep(base_delay * (2 ** attempt))
                continue
            raise


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of documents (corpus side)."""

    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        """Embed a single query (query side)."""

    @property
    @abstractmethod
    def model_id(self) -> str:
        """Stable identifier of the embedding model (used to key collections)."""

    @property
    @abstractmethod
    def dim(self) -> int:
        """Embedding dimensionality."""


class LLMProvider(ABC):
    @abstractmethod
    def generate(self, system: str, user: str) -> str:
        """Deterministic (temp=0) completion given a system + user prompt."""

    @property
    @abstractmethod
    def model_id(self) -> str:
        ...


def build_embedding_provider(settings: Settings) -> EmbeddingProvider:
    from .embeddings import GeminiEmbeddings, LocalEmbeddings, OpenAIEmbeddings

    backend = settings.embedding_backend
    if backend == EmbeddingBackend.GEMINI:
        return GeminiEmbeddings(settings)
    if backend == EmbeddingBackend.OPENAI:
        return OpenAIEmbeddings(settings)
    if backend == EmbeddingBackend.LOCAL:
        return LocalEmbeddings(settings)
    raise BackendError(f"Unknown embedding backend: {backend!r}")


def build_llm_provider(settings: Settings) -> LLMProvider:
    from .llm import AnthropicLLM, GeminiLLM, GroqLLM, OllamaLLM, OpenAILLM

    backend = settings.llm_backend
    if backend == LLMBackend.GEMINI:
        return GeminiLLM(settings)
    if backend == LLMBackend.OPENAI:
        return OpenAILLM(settings)
    if backend == LLMBackend.ANTHROPIC:
        return AnthropicLLM(settings)
    if backend == LLMBackend.OLLAMA:
        return OllamaLLM(settings)
    if backend == LLMBackend.GROQ:
        return GroqLLM(settings)
    raise BackendError(f"Unknown LLM backend: {backend!r}")
