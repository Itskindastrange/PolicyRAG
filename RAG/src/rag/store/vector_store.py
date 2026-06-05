"""Persistent Chroma vector store.

One collection per embedding model (``policy_<sanitized model id>``) so vectors
of different dimensions/semantics never mix. We supply our own embeddings
(documents on upsert, the query on search) rather than a Chroma embedding
function, keeping the provider abstraction the single source of truth.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import chromadb

from ..config import Settings
from ..ingest.chunker import Chunk
from ..logging_utils import get_logger, log_event
from ..paths import project_root, safe_resolve
from ..providers.base import EmbeddingProvider

_log = get_logger("rag.store.vector_store")

_METADATA_FIELDS = ("policy_no", "policy_title", "section_id", "section_title", "page", "source", "content_hash")


@dataclass(frozen=True)
class Hit:
    chunk_id: str
    text: str
    metadata: dict
    score: float  # cosine similarity in roughly [0, 1]


def _sanitize(model_id: str) -> str:
    name = re.sub(r"[^a-zA-Z0-9]+", "_", model_id).strip("_").lower()
    return name or "default"


class VectorStore:
    def __init__(self, settings: Settings, embedder: EmbeddingProvider):
        self._settings = settings
        self._embedder = embedder
        chroma_dir = safe_resolve(project_root(), settings.chroma_dir)
        chroma_dir.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(chroma_dir))
        self._collection_name = f"policy_{_sanitize(embedder.model_id)}"
        self._collection = self._client.get_or_create_collection(
            name=self._collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    @property
    def collection_name(self) -> str:
        return self._collection_name

    def upsert(self, chunks: list[Chunk]) -> int:
        if not chunks:
            return 0
        embeddings = self._embedder.embed_documents([c.text for c in chunks])
        self._collection.upsert(
            ids=[c.id for c in chunks],
            embeddings=embeddings,
            documents=[c.text for c in chunks],
            metadatas=[{f: getattr(c, f) for f in _METADATA_FIELDS} for c in chunks],
        )
        log_event(_log, "upsert", collection=self._collection_name, count=len(chunks))
        return len(chunks)

    def query(self, text: str, k: int) -> list[Hit]:
        qvec = self._embedder.embed_query(text)
        res = self._collection.query(
            query_embeddings=[qvec],
            n_results=k,
            include=["documents", "metadatas", "distances"],
        )
        hits: list[Hit] = []
        ids = res.get("ids", [[]])[0]
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]
        for cid, doc, meta, dist in zip(ids, docs, metas, dists):
            hits.append(Hit(chunk_id=cid, text=doc, metadata=dict(meta or {}), score=1.0 - float(dist)))
        return hits

    def count(self) -> int:
        return self._collection.count()

    def reset(self) -> None:
        self._client.delete_collection(self._collection_name)
        self._collection = self._client.get_or_create_collection(
            name=self._collection_name,
            metadata={"hnsw:space": "cosine"},
        )
