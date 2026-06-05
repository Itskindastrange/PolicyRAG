"""Logging helpers with built-in secret redaction.

Use :func:`get_logger` for a configured stdlib logger and :func:`log_event`
for structured, content-free event lines. Fields whose name looks like a
credential are redacted automatically.
"""

from __future__ import annotations

import logging
import os

_SECRET_HINTS = ("key", "token", "secret", "password", "passwd", "credential", "auth", "bearer")
_REDACTED = "***"


def _sanitize_value(value) -> str:
    """Flatten newlines/control chars so values can't forge extra log lines."""
    return str(value).replace("\n", " ").replace("\r", " ").replace("\t", " ")


def get_logger(name: str) -> logging.Logger:
    """Return a stdlib logger, configured once at INFO (or ``RAG_LOG_LEVEL``)."""
    logger = logging.getLogger(name)
    if not logging.getLogger().handlers and not logger.handlers:
        level = os.environ.get("RAG_LOG_LEVEL", "INFO").upper()
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(getattr(logging, level, logging.INFO))
        logger.propagate = False
    return logger


def _is_secret(field_name: str) -> bool:
    lowered = field_name.lower()
    return any(hint in lowered for hint in _SECRET_HINTS)


def log_event(logger: logging.Logger, event: str, **fields) -> None:
    """Log a structured ``event=<name> k=v ...`` line, redacting secret fields.

    Only pass non-sensitive metadata (counts, ids, backend names). Any field
    whose name suggests a credential is replaced with ``***``.
    """
    parts = [f"event={event}"]
    for name, value in fields.items():
        parts.append(f"{name}={_REDACTED if _is_secret(name) else _sanitize_value(value)}")
    logger.info(" ".join(parts))
