import pytest

from rag.errors import RetrievalError
from rag.generate.answerer import Answer, Answerer
from rag.generate.prompt import REFUSAL
from rag.retrieve.retriever import RetrievalResult
from rag.store.vector_store import Hit


def _hit(section_id, policy_no, score=0.9):
    return Hit(
        chunk_id=section_id,
        text=f"body for {section_id}",
        metadata={"section_id": section_id, "section_title": "T", "page": 9, "policy_no": policy_no},
        score=score,
    )


class FakeRetriever:
    def __init__(self, result):
        self._result = result

    def retrieve(self, query):
        return self._result


class FakeLLM:
    def __init__(self, output="x"):
        self.output = output
        self.called = False

    def generate(self, system, user):
        self.called = True
        return self.output


def _not_gated(hits):
    return RetrievalResult(hits=hits, gated=False, best_score=hits[0].score if hits else 0.0)


def test_gated_retrieval_refuses_without_calling_llm():
    llm = FakeLLM("should not be used")
    result = RetrievalResult(hits=[_hit("4.1.b", 4, 0.1)], gated=True, best_score=0.1)
    answer = Answerer(FakeRetriever(result), llm).ask("anything")
    assert answer.refused is True
    assert answer.text == REFUSAL
    assert llm.called is False  # layer-1: no LLM call


def test_normal_answer_maps_single_citation():
    hits = [_hit("4.1.b", 4), _hit("4.2.a", 4)]
    llm = FakeLLM("Employees get 22 paid leaves per year [S1].")
    answer = Answerer(FakeRetriever(_not_gated(hits)), llm).ask("How many leaves?")
    assert isinstance(answer, Answer)
    assert answer.refused is False
    assert len(answer.citations) == 1
    assert answer.citations[0].section_id == "4.1.b"
    assert answer.citations[0].policy_no == 4


def test_llm_refusal_text_marks_refused():
    hits = [_hit("9.9", 9)]
    answer = Answerer(FakeRetriever(_not_gated(hits)), FakeLLM(REFUSAL)).ask("unknown thing")
    assert answer.refused is True
    assert answer.citations == []


def test_uncited_answer_is_suppressed_as_ungrounded():
    hits = [_hit("4.1.b", 4)]
    answer = Answerer(FakeRetriever(_not_gated(hits)), FakeLLM("22 leaves, trust me.")).ask("How many?")
    assert answer.refused is True
    assert answer.text == REFUSAL


def test_multiple_citations_deduped():
    hits = [_hit("4.1.b", 4), _hit("4.2.a", 4)]
    llm = FakeLLM("Total is 22 [S1][S2], and casual leave too [S1].")
    answer = Answerer(FakeRetriever(_not_gated(hits)), llm).ask("q")
    assert [c.section_id for c in answer.citations] == ["4.1.b", "4.2.a"]


@pytest.mark.parametrize("bad", ["", "   ", "x" * 2001])
def test_invalid_query_raises(bad):
    with pytest.raises(RetrievalError):
        Answerer(FakeRetriever(_not_gated([_hit("1", 1)])), FakeLLM()).ask(bad)
