"""PDF text + table extraction via pdfplumber.

Produces one :class:`Page` per PDF page, each carrying raw text and any
extracted tables. Path access is sandboxed under the project root.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber

from ..errors import IngestionError
from ..logging_utils import get_logger, log_event
from ..paths import project_root, safe_resolve

_log = get_logger("rag.ingest.pdf_loader")

# A table is a grid of optional cell strings, as returned by pdfplumber.
Table = list[list[str | None]]


@dataclass(frozen=True)
class Page:
    page_no: int  # 1-based
    text: str
    tables: list[Table] = field(default_factory=list)


def load_pages(pdf_path: str | Path, base: Path | None = None) -> list[Page]:
    """Load every page of ``pdf_path`` as a :class:`Page`.

    ``pdf_path`` may be absolute or relative to ``base`` (default: project
    root). Raises :class:`IngestionError` if the file is missing or unreadable.
    """
    base_dir = base or project_root()
    try:
        resolved = safe_resolve(base_dir, pdf_path)
    except Exception as exc:  # UnsafePathError or bad path
        raise IngestionError(f"Refusing to read PDF outside project: {pdf_path!r} ({exc})") from exc

    if not resolved.is_file():
        raise IngestionError(f"Source PDF not found or not a file: {resolved}")

    pages: list[Page] = []
    try:
        with pdfplumber.open(resolved) as pdf:
            for i, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                tables = [t for t in (page.extract_tables() or []) if t]
                pages.append(Page(page_no=i, text=text, tables=tables))
    except IngestionError:
        raise
    except Exception as exc:
        raise IngestionError(f"Failed to parse PDF {resolved.name}: {exc}") from exc

    log_event(_log, "pdf_loaded", file=resolved.name, pages=len(pages))
    return pages
