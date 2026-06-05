"""Provider abstractions and factories.

Embeddings and LLMs are pluggable: the concrete backend is chosen by
configuration and built through :func:`build_embedding_provider` /
:func:`build_llm_provider`. Concrete classes live in sibling modules and are
imported lazily inside the factories to avoid import cycles and to keep
optional SDKs out of the import path until actually selected.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from ..config import EmbeddingBackend, LLMBackend, Settings
from ..errors import BackendError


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
    from .llm import AnthropicLLM, GeminiLLM, OllamaLLM, OpenAILLM

    backend = settings.llm_backend
    if backend == LLMBackend.GEMINI:
        return GeminiLLM(settings)
    if backend == LLMBackend.OPENAI:
        return OpenAILLM(settings)
    if backend == LLMBackend.ANTHROPIC:
        return AnthropicLLM(settings)
    if backend == LLMBackend.OLLAMA:
        return OllamaLLM(settings)
    raise BackendError(f"Unknown LLM backend: {backend!r}")
