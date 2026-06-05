"""Safe path resolution under a permitted base directory.

All filesystem access derived from configuration or user input flows through
:func:`safe_resolve`, which collapses ``..`` segments and symlinks, then
verifies the result stays inside ``base``. This closes path-traversal and
symlink-escape holes before any open/read occurs.
"""

from __future__ import annotations

from pathlib import Path

from .errors import UnsafePathError


def project_root() -> Path:
    """Absolute path to the project root (the ``RAG/`` directory).

    Anchors relative paths from configuration (``source_pdf``, ``chroma_dir``)
    so they resolve consistently regardless of the process working directory.
    Layout: ``<root>/src/rag/paths.py`` → ``parents[2]`` is the root.
    """
    return Path(__file__).resolve().parents[2]


def safe_resolve(base: Path | str, candidate: Path | str) -> Path:
    """Resolve ``candidate`` (absolute, or relative to ``base``) within ``base``.

    Returns the fully-resolved absolute path. Raises :class:`UnsafePathError`
    if the resolved path escapes ``base``.
    """
    base_resolved = Path(base).resolve()
    candidate_path = Path(candidate)
    combined = candidate_path if candidate_path.is_absolute() else base_resolved / candidate_path
    resolved = combined.resolve()

    if not resolved.is_relative_to(base_resolved):
        raise UnsafePathError(
            f"Path {candidate!r} resolves outside the permitted directory {str(base_resolved)!r}."
        )
    return resolved
