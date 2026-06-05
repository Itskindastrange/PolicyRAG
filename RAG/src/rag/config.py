"""Runtime configuration via environment / ``.env`` (pydantic-settings).

Two validation layers:

* **Parse-time** — unknown backend names or out-of-range numbers fail when
  settings are loaded (surfaced as :class:`ConfigError`).
* **Runtime** — :meth:`Settings.validate_runtime` checks that the API key for
  the *selected* backend is present, just before any backend is built.
"""

from __future__ import annotations

import enum
from functools import lru_cache

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from .errors import ConfigError


class EmbeddingBackend(str, enum.Enum):
    GEMINI = "gemini"
    OPENAI = "openai"
    LOCAL = "local"


class LLMBackend(str, enum.Enum):
    GEMINI = "gemini"
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    OLLAMA = "ollama"
    GROQ = "groq"


# Which env credential each backend requires (None => keyless).
_EMBED_KEY_FIELD = {
    EmbeddingBackend.GEMINI: "google_api_key",
    EmbeddingBackend.OPENAI: "openai_api_key",
    EmbeddingBackend.LOCAL: None,
}
_LLM_KEY_FIELD = {
    LLMBackend.GEMINI: "google_api_key",
    LLMBackend.OPENAI: "openai_api_key",
    LLMBackend.ANTHROPIC: "anthropic_api_key",
    LLMBackend.OLLAMA: None,
    LLMBackend.GROQ: "groq_api_key",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Embeddings
    embedding_backend: EmbeddingBackend = EmbeddingBackend.GEMINI
    embedding_model: str = "gemini-embedding-001"

    # LLM
    llm_backend: LLMBackend = LLMBackend.GEMINI
    llm_model: str = "gemini-2.5-flash-lite"

    # Chunking (word-count proxy for tokens)
    max_chunk_tokens: int = Field(default=350, ge=50, le=2000)
    chunk_overlap: int = Field(default=50, ge=0, le=500)

    # Retrieval
    top_k: int = Field(default=6, ge=1, le=50)
    min_relevance: float = Field(default=0.30, ge=0.0, le=1.0)
    rerank: bool = False

    # Paths (resolved against the project root by callers via safe_resolve)
    chroma_dir: str = "data/chroma"
    source_pdf: str = "docs/Policies-2026-Analytiverse.pdf"

    # Credentials
    google_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    groq_api_key: str = ""
    ollama_host: str = "http://localhost:11434"

    def validate_runtime(self) -> "Settings":
        """Ensure the API key for each selected backend is present.

        Raises :class:`ConfigError` naming the missing variable. Keyless
        backends (``local`` embeddings, ``ollama`` LLM) never require a key.
        """
        for label, field in (
            (f"embedding backend '{self.embedding_backend.value}'", _EMBED_KEY_FIELD[self.embedding_backend]),
            (f"LLM backend '{self.llm_backend.value}'", _LLM_KEY_FIELD[self.llm_backend]),
        ):
            if field and not getattr(self, field):
                raise ConfigError(
                    f"{label} requires {field.upper()} to be set "
                    f"(add it to your .env or environment)."
                )
        return self


def load_settings(**overrides) -> Settings:
    """Build :class:`Settings`, translating validation failures to ConfigError.

    Test/override hook: pass ``_env_file=None`` to ignore the on-disk ``.env``,
    or any field name to override it directly.
    """
    try:
        return Settings(**overrides)
    except ValidationError as exc:
        raise ConfigError(f"Invalid configuration: {exc}") from exc


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached settings loaded from environment / ``.env``."""
    return load_settings()
