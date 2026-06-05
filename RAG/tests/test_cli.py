import json

import pytest
from click.testing import CliRunner

import rag.cli as cli_mod
from rag.cli import cli
from rag.config import load_settings
from rag.errors import BackendError
from rag.generate.answerer import Answer, Citation
from rag.store.vector_store import Hit


class FakeAnswerer:
    def __init__(self, answer):
        self._answer = answer

    def ask(self, question):
        return self._answer


def _patch_answerer(monkeypatch, answer):
    monkeypatch.setattr(cli_mod, "build_answerer", lambda settings: FakeAnswerer(answer))


def test_ask_prints_answer_and_sources(monkeypatch):
    answer = Answer(
        text="Employees get 22 paid leaves per year [S1].",
        citations=[Citation("4.1.b", "Leave Types > Total Leave Entitlement", 4, 9)],
        retrieved=[],
        refused=False,
    )
    _patch_answerer(monkeypatch, answer)
    res = CliRunner().invoke(cli, ["ask", "How many leaves?", "--show-sources"])
    assert res.exit_code == 0
    assert "22 paid leaves" in res.output
    assert "[4.1.b]" in res.output and "p.9" in res.output


def test_ask_json_output(monkeypatch):
    answer = Answer("X [S1].", [Citation("4.1.b", "T", 4, 9)], [], False)
    _patch_answerer(monkeypatch, answer)
    res = CliRunner().invoke(cli, ["ask", "q", "--json"])
    assert res.exit_code == 0
    payload = json.loads(res.output)
    assert payload["refused"] is False
    assert payload["citations"][0]["section_id"] == "4.1.b"


def test_ask_backend_error_exits_nonzero(monkeypatch):
    def boom(settings):
        raise BackendError("no key")

    monkeypatch.setattr(cli_mod, "build_answerer", boom)
    res = CliRunner().invoke(cli, ["ask", "q"])
    assert res.exit_code == 1
    assert "Error:" in res.output


# ── End-to-end (real PDF + Gemini): gated on key ───────────────────────
_KEY = load_settings().google_api_key
requires_gemini = pytest.mark.skipif(not _KEY, reason="GOOGLE_API_KEY not set")


@requires_gemini
@pytest.mark.integration
def test_end_to_end_ingest_then_ask(tmp_path):
    # Uses the real default Gemini stack against the real PDF.
    res_ingest = CliRunner().invoke(cli, ["ingest"])
    assert res_ingest.exit_code == 0, res_ingest.output

    res = CliRunner().invoke(cli, ["ask", "How many paid leaves per year?", "--show-sources"])
    assert res.exit_code == 0, res.output
    assert "22" in res.output

    refusal = CliRunner().invoke(cli, ["ask", "What is the refund policy for laptops?"])
    assert refusal.exit_code == 0
    assert "cannot find enough information" in refusal.output.lower()
