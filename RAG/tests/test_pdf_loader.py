import pytest

from rag.errors import IngestionError
from rag.ingest.pdf_loader import Page, load_pages
from rag.paths import project_root

PDF_REL = "docs/Policies-2026-Analytiverse.pdf"
PDF_EXISTS = (project_root() / PDF_REL).exists()
requires_pdf = pytest.mark.skipif(not PDF_EXISTS, reason="source PDF not present")


@requires_pdf
@pytest.mark.integration
def test_load_pages_yields_14_pages():
    pages = load_pages(PDF_REL)
    assert len(pages) == 14
    assert all(isinstance(p, Page) for p in pages)
    assert [p.page_no for p in pages] == list(range(1, 15))


@requires_pdf
@pytest.mark.integration
def test_leave_table_on_page_9():
    pages = load_pages(PDF_REL)
    page9 = next(p for p in pages if p.page_no == 9)
    assert len(page9.tables) >= 1


@requires_pdf
@pytest.mark.integration
def test_text_contains_known_numeric():
    pages = load_pages(PDF_REL)
    full_text = "\n".join(p.text for p in pages).lower()
    assert "22" in full_text and "leave" in full_text


def test_unreadable_path_raises_ingestion_error():
    with pytest.raises(IngestionError):
        load_pages("docs/does-not-exist.pdf")
