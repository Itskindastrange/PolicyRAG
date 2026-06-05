"""Answer orchestration: retrieve → gate → generate → cite.

Two-layer refusal:

* **Layer 1** — if retrieval is gated (best score below threshold) we refuse
  *without calling the LLM*.
* **Layer 2** — after generation we refuse if the model emitted the refusal
  sentence or produced no ``[S#]`` citation (an uncited answer is treated as
  ungrounded and suppressed).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..errors import RetrievalError
from ..logging_utils import get_logger, log_event
from ..store.vector_store import Hit
from .prompt import REFUSAL, SYSTEM, build_context, build_user

_log = get_logger("rag.generate.answerer")

_MAX_QUERY_LEN = 2000
_CITATION_RE = re.compile(r"\[S(\d+)\]")


@dataclass(frozen=True)
class Citation:
    section_id: str
    section_title: str
    policy_no: int
    page: object  # int, or "?" when unknown


@dataclass(frozen=True)
class Answer:
    text: str
    citations: list[Citation] = field(default_factory=list)
    retrieved: list[Hit] = field(default_factory=list)
    refused: bool = False


def _parse_citations(output: str, source_map: dict[int, dict]) -> list[Citation]:
    citations: list[Citation] = []
    seen: set[int] = set()
    for raw in _CITATION_RE.findall(output):
        n = int(raw)
        if n in seen or n not in source_map:
            continue
        seen.add(n)
        meta = source_map[n]
        citations.append(
            Citation(
                section_id=meta.get("section_id", "?"),
                section_title=meta.get("section_title", ""),
                policy_no=meta.get("policy_no", 0),
                page=meta.get("page", "?"),
            )
        )
    return citations


class Answerer:
    def __init__(self, retriever, llm):
        self._retriever = retriever
        self._llm = llm

    @property
    def llm(self):
        return self._llm

    def ask(self, query: str) -> Answer:
        q = (query or "").strip()
        if not q:
            raise RetrievalError("Query must not be empty.")
        if len(q) > _MAX_QUERY_LEN:
            raise RetrievalError(f"Query too long (max {_MAX_QUERY_LEN} characters).")

        result = self._retriever.retrieve(q)

        # Layer 1: relevance gate — refuse before any LLM call.
        if result.gated:
            log_event(_log, "answer", refused=True, layer=1, citations=0)
            return Answer(text=REFUSAL, citations=[], retrieved=result.hits, refused=True)

        context, source_map = build_context(result.hits)
        output = self._llm.generate(SYSTEM, build_user(q, context)).strip()

        # Layer 2a: model emitted the refusal sentence.
        if REFUSAL.lower() in output.lower():
            log_event(_log, "answer", refused=True, layer=2, citations=0)
            return Answer(text=REFUSAL, citations=[], retrieved=result.hits, refused=True)

        citations = _parse_citations(output, source_map)

        # Layer 2b: an uncited answer is ungrounded — suppress it.
        if not citations:
            log_event(_log, "answer", refused=True, layer=2, citations=0)
            return Answer(text=REFUSAL, citations=[], retrieved=result.hits, refused=True)

        log_event(_log, "answer", refused=False, citations=len(citations))
        return Answer(text=output, citations=citations, retrieved=result.hits, refused=False)
