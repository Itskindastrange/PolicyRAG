from rag.config import load_settings
from rag.retrieve.retriever import Retriever, RetrievalResult
from rag.store.vector_store import Hit


class FakeStore:
    def __init__(self, hits):
        self._hits = hits
        self.last_k = None

    def query(self, text, k):
        self.last_k = k
        return self._hits


def _hit(cid, score):
    return Hit(chunk_id=cid, text=f"text {cid}", metadata={"section_id": cid}, score=score)


def test_gated_when_best_below_threshold():
    settings = load_settings(_env_file=None, min_relevance=0.30, top_k=6)
    store = FakeStore([_hit("a", 0.20), _hit("b", 0.10)])
    result = Retriever(store, settings).retrieve("q")
    assert isinstance(result, RetrievalResult)
    assert result.gated is True
    assert result.hits  # hits still returned for transparency
    assert store.last_k == 6


def test_not_gated_when_best_at_or_above_threshold():
    settings = load_settings(_env_file=None, min_relevance=0.30)
    store = FakeStore([_hit("a", 0.55), _hit("b", 0.40)])
    result = Retriever(store, settings).retrieve("q")
    assert result.gated is False
    assert [h.chunk_id for h in result.hits] == ["a", "b"]  # order preserved


def test_empty_hits_are_gated():
    settings = load_settings(_env_file=None, min_relevance=0.30)
    result = Retriever(FakeStore([]), settings).retrieve("q")
    assert result.gated is True
    assert result.hits == []
