"""Top-k retrieval with a relevance gate (layer-1 refusal)."""

from __future__ import annotations

from dataclasses import dataclass

from ..config import Settings
from ..logging_utils import get_logger, log_event
from ..store.vector_store import Hit
from .reranker import maybe_rerank

_log = get_logger("rag.retrieve.retriever")


@dataclass(frozen=True)
class RetrievalResult:
    hits: list[Hit]
    gated: bool       # True => best hit below threshold; answer should be refused
    best_score: float


class Retriever:
    def __init__(self, store, settings: Settings):
        self._store = store
        self._settings = settings

    def retrieve(self, query: str) -> RetrievalResult:
        hits = self._store.query(query, self._settings.top_k)
        hits = maybe_rerank(query, hits, self._settings)
        best = hits[0].score if hits else 0.0
        gated = (not hits) or best < self._settings.min_relevance
        log_event(
            _log, "retrieve", k=self._settings.top_k, n=len(hits),
            best=round(best, 4), gated=gated,
        )
        return RetrievalResult(hits=hits, gated=gated, best_score=best)
