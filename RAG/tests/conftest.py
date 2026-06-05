"""Shared test fixtures."""

from __future__ import annotations

import math

from rag.ingest.chunker import Chunk
from rag.providers.base import EmbeddingProvider

_DIM = 16


class FakeEmbeddings(EmbeddingProvider):
    """Deterministic, network-free embedder for store/retriever tests.

    Hashes tokens into a fixed-width bag-of-words vector and L2-normalizes it,
    so identical text yields identical vectors (cosine similarity 1.0) and
    overlapping text scores higher than disjoint text.
    """

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * _DIM
        for tok in text.lower().split():
            v[hash(tok) % _DIM] += 1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]

    def embed_documents(self, texts):
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(text)

    @property
    def model_id(self) -> str:
        return "fake-emb-v1"

    @property
    def dim(self) -> int:
        return _DIM


def make_chunk(cid: str, text: str, section_id: str = "1.1.a", policy_no: int = 1) -> Chunk:
    return Chunk(
        id=cid,
        text=text,
        policy_no=policy_no,
        policy_title="Test Policy",
        section_id=section_id,
        section_title="Breadcrumb",
        page=1,
        source="test.pdf",
        content_hash=f"hash-{cid}",
    )
