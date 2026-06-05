"""Ingestion orchestration: load PDF → chunk → embed → upsert into Chroma.

Idempotent: chunk ids are deterministic, so re-running ingest replaces rather
than duplicates. Logs counts only — never document content.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import Settings
from .ingest.chunker import chunk_pages
from .ingest.pdf_loader import load_pages
from .logging_utils import get_logger, log_event
from .providers.base import build_embedding_provider
from .store.vector_store import VectorStore

_log = get_logger("rag.pipeline")


@dataclass(frozen=True)
class IngestReport:
    n_chunks: int
    collection: str
    source: str


def ingest(settings: Settings) -> IngestReport:
    settings.validate_runtime()
    pages = load_pages(settings.source_pdf)
    chunks = chunk_pages(pages, settings)

    embedder = build_embedding_provider(settings)
    store = VectorStore(settings, embedder)
    store.upsert(chunks)

    report = IngestReport(
        n_chunks=len(chunks),
        collection=store.collection_name,
        source=settings.source_pdf,
    )
    log_event(_log, "ingest_complete", chunks=report.n_chunks, collection=report.collection)
    return report
