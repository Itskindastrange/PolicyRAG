import pytest
from fastapi.testclient import TestClient

import rag.web.app as webapp
from rag.generate.answerer import Answer, Citation


class FakeAnswerer:
    def __init__(self, answer):
        self._answer = answer

    def ask(self, question):
        return self._answer


@pytest.fixture
def client(monkeypatch):
    answer = Answer(
        text="Employees get 22 paid leaves per year [S1].",
        citations=[Citation("4.1.b", "Total Leave Entitlement", 4, 9)],
        retrieved=[],
        refused=False,
    )
    monkeypatch.setattr(webapp, "build_answerer", lambda settings: FakeAnswerer(answer))
    webapp._answerer = None  # reset cached instance
    yield TestClient(webapp.app)
    webapp._answerer = None


def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_ask_returns_answer_and_citations(client):
    r = client.post("/api/ask", json={"question": "How many leaves?"})
    assert r.status_code == 200
    body = r.json()
    assert "22" in body["answer"]
    assert body["refused"] is False
    assert body["citations"][0]["section_id"] == "4.1.b"


def test_empty_question_rejected(client):
    r = client.post("/api/ask", json={"question": ""})
    assert r.status_code == 422  # pydantic min_length


def test_index_served(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "Analytiverse Policy Assistant" in r.text


def test_security_headers_present(client):
    r = client.get("/healthz")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in r.headers["content-security-policy"]


def test_backend_error_returns_generic_detail(monkeypatch):
    from rag.errors import BackendError

    def boom(settings):
        raise BackendError("Gemini failed at https://internal.host/v1 key=leaky")

    monkeypatch.setattr(webapp, "build_answerer", boom)
    webapp._answerer = None
    r = TestClient(webapp.app, raise_server_exceptions=False).post("/api/ask", json={"question": "hi"})
    assert r.status_code == 502
    detail = r.json()["detail"]
    assert "internal.host" not in detail and "leaky" not in detail
    webapp._answerer = None
