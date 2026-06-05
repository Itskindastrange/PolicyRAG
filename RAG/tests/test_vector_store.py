import pytest

from conftest import FakeEmbeddings, make_chunk
from rag.config import load_settings
from rag.store.vector_store import Hit, VectorStore

_TEST_CHROMA = "data/_test_chroma"


@pytest.fixture
def store():
    # chromadb caches PersistentClient per path (singleton); reset() — not
    # rmtree — is the safe way to get a clean collection between tests.
    settings = load_settings(_env_file=None, chroma_dir=_TEST_CHROMA)
    vs = VectorStore(settings, FakeEmbeddings())
    vs.reset()  # start empty
    return vs


_CHUNKS = [
    make_chunk("id_leave", "annual leave entitlement twenty two paid days per year", "4.1.b", 4),
    make_chunk("id_harass", "harassment reporting complaint procedure workforce", "2.3", 2),
    make_chunk("id_notice", "notice period permanent employees forty five days", "7.1.b", 7),
]


def test_collection_name_keyed_by_model():
    settings = load_settings(_env_file=None, chroma_dir=_TEST_CHROMA)
    vs = VectorStore(settings, FakeEmbeddings())
    assert vs.collection_name == "policy_fake_emb_v1"


def test_upsert_then_query_returns_nearest(store):
    assert store.upsert(_CHUNKS) == 3
    assert store.count() == 3

    hits = store.query("leave entitlement paid days", k=3)
    assert hits and isinstance(hits[0], Hit)
    assert hits[0].chunk_id == "id_leave"
    assert 0.0 <= hits[0].score <= 1.0
    # metadata round-trips
    assert hits[0].metadata["section_id"] == "4.1.b"
    assert hits[0].metadata["policy_no"] == 4


def test_reupsert_is_idempotent(store):
    store.upsert(_CHUNKS)
    store.upsert(_CHUNKS)  # same ids again
    assert store.count() == 3
