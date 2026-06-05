import pytest

from rag.config import load_settings
from rag.ingest.chunker import Chunk, chunk_pages
from rag.ingest.pdf_loader import Page, load_pages
from rag.paths import project_root

SETTINGS = load_settings(_env_file=None)


def _page(text, page_no=1, tables=None):
    return Page(page_no=page_no, text=text, tables=tables or [])


def test_leaf_chunk_basic_metadata():
    text = (
        "1.Code of Conduct Policy\n"
        "Purpose:\n"
        "Sets standards of behavior.\n"
        "1.1 Core Principles:\n"
        "1.1.a: Respect and Professionalism:\n"
        "Treat all colleagues with respect.\n"
        "Avoid discrimination of any kind.\n"
        "1.1.b: Integrity and Honesty:\n"
        "Be truthful in all communications.\n"
    )
    chunks = chunk_pages([_page(text)], SETTINGS)
    leaf = next(c for c in chunks if c.section_id == "1.1.a")
    assert leaf.policy_no == 1
    assert "Code of Conduct" in leaf.policy_title
    assert "Respect" in leaf.section_title  # breadcrumb carries leaf/section title
    assert "Core Principles" in leaf.section_title
    assert "respect" in leaf.text.lower()
    assert leaf.page == 1


def test_purpose_block_under_policy_is_captured():
    text = (
        "1.Code of Conduct Policy\n"
        "Purpose:\n"
        "This sets forth the standards of behavior expected.\n"
        "1.1 Core Principles:\n"
        "1.1.a: Respect:\n"
        "Body.\n"
    )
    chunks = chunk_pages([_page(text)], SETTINGS)
    texts = " ".join(c.text for c in chunks).lower()
    assert "standards of behavior" in texts


def test_oversize_leaf_splits_with_overlap():
    settings = load_settings(_env_file=None, max_chunk_tokens=50, chunk_overlap=10)
    body = " ".join(f"word{i}" for i in range(200))
    text = "2. Sample Policy\n2.1.a: Big Leaf:\n" + body + "\n"
    chunks = [c for c in chunk_pages([_page(text)], settings) if c.section_id == "2.1.a"]
    assert len(chunks) >= 2
    assert len({c.id for c in chunks}) == len(chunks)  # distinct ids
    assert all(c.section_id == "2.1.a" for c in chunks)


def test_deterministic_ids():
    text = "3. P\n3.1.a: Leaf:\nSome body text here.\n"
    a = chunk_pages([_page(text)], SETTINGS)
    b = chunk_pages([_page(text)], SETTINGS)
    assert [c.id for c in a] == [c.id for c in b]
    assert [c.content_hash for c in a] == [c.content_hash for c in b]


def test_section_without_leaf_is_chunked():
    text = "5. Attendance Policy\n5.1. Purpose:\nDefine attendance expectations clearly.\n"
    chunks = chunk_pages([_page(text)], SETTINGS)
    sec = next(c for c in chunks if c.section_id == "5.1")
    assert sec.policy_no == 5
    assert "attendance expectations" in sec.text.lower()


def test_table_emitted_as_chunk():
    table = [["Leave", "Eligibility"], ["Sick", "After probation"]]
    text = "4. Leave Policy\n4.2 Leave Types:\nIntro line.\n"
    chunks = chunk_pages([_page(text, tables=[table])], SETTINGS)
    table_chunks = [c for c in chunks if "After probation" in c.text]
    assert table_chunks
    assert table_chunks[0].policy_no == 4


# ── Real-PDF integration: pin the load-bearing numeric chunks ──────────
PDF_REL = "docs/Policies-2026-Analytiverse.pdf"
requires_pdf = pytest.mark.skipif(
    not (project_root() / PDF_REL).exists(), reason="source PDF not present"
)


@requires_pdf
@pytest.mark.integration
def test_real_pdf_chunks_cover_policies_and_numerics():
    pages = load_pages(PDF_REL)
    chunks = chunk_pages(pages, SETTINGS)
    by_section = {}
    for c in chunks:
        by_section.setdefault(c.section_id, []).append(c)

    # All 7 policies represented
    assert {c.policy_no for c in chunks} == {1, 2, 3, 4, 5, 6, 7}

    def section_text(sid):
        return " ".join(c.text for c in by_section.get(sid, [])).lower()

    assert "22" in section_text("4.1.b")          # total leave entitlement
    assert "60" in section_text("4.2.b")          # maternity
    assert ("three" in section_text("4.2.c") or "03" in section_text("4.2.c") or "3" in section_text("4.2.c"))  # paternity
    # No TOC-only empty chunks: every chunk has real body text
    assert all(len(c.text.strip()) > 0 for c in chunks)
    assert all(isinstance(c, Chunk) for c in chunks)
