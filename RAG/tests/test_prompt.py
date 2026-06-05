from conftest import make_chunk
from rag.generate.prompt import REFUSAL, SYSTEM, build_context, build_user
from rag.store.vector_store import Hit


def _hit(section_id, text, page=4, title="Breadcrumb"):
    return Hit(
        chunk_id=section_id,
        text=text,
        metadata={"section_id": section_id, "section_title": title, "page": page, "policy_no": 4},
        score=0.9,
    )


def test_context_block_labels_and_source_map():
    hits = [_hit("4.1.b", "22 paid leaves per year"), _hit("4.2.b", "60 days maternity")]
    context, source_map = build_context(hits)
    assert "[S1]" in context and "4.1.b" in context
    assert "[S2]" in context
    assert source_map[1]["section_id"] == "4.1.b"
    assert source_map[2]["section_id"] == "4.2.b"


def test_empty_hits_note_no_context():
    context, source_map = build_context([])
    assert "No relevant policy sections found." in context
    assert source_map == {}


def test_build_user_includes_query_and_refusal_instruction():
    user = build_user("How many leaves?", "[S1] ...")
    assert "How many leaves?" in user
    assert REFUSAL in user


def test_system_prompt_demands_citations_and_grounding():
    assert "[S1]" in SYSTEM
    assert REFUSAL in SYSTEM
    assert "outside knowledge" in SYSTEM.lower()
