"""Typed exceptions for the RAG system.

Every error carries an actionable, human-readable message. The CLI and web
layers catch :class:`RagError` to render friendly output without leaking stack
traces or secrets.
"""

from __future__ import annotations


class RagError(Exception):
    """Base class for all RAG errors."""


class UnsafePathError(RagError):
    """A path escaped its permitted base directory (traversal attempt)."""


class ConfigError(RagError):
    """Invalid or incomplete configuration (bad backend, missing key)."""


class BackendError(RagError):
    """A provider backend is unavailable (missing SDK, key, or service)."""


class IngestionError(RagError):
    """The source document could not be read or parsed."""


class RetrievalError(RagError):
    """A query was invalid or retrieval failed."""
