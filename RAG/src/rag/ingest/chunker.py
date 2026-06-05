"""Section-aware chunker for the policy PDF.

Parses the ``N`` / ``N.N`` / ``N.N.x`` heading hierarchy into leaf-level
chunks, each carrying a breadcrumb (policy → section → leaf) so the embedded
text is self-describing. Design notes:

* The PDF's first pages are a table of contents (headings with no body); those
  are detected by heading density and skipped so we never emit empty chunks.
* A heading is only accepted if its title starts with an uppercase letter,
  which rejects in-body decimals like "5.5 leaves granted ...".
* Whole tables are emitted as standalone chunks tagged to the active section.
* Oversize leaves are split into overlapping windows; ids are a deterministic
  sha256 of ``section_id + text`` so re-ingesting is idempotent.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from ..config import Settings
from ..logging_utils import get_logger, log_event

_log = get_logger("rag.ingest.chunker")

# Heading patterns, matched most-specific first. Title (group 2) may be empty.
_LEAF_RE = re.compile(r"^\s*(\d+\.\d+\.[a-z])\b[.:]?\s*(.*)$")
_SECTION_RE = re.compile(r"^\s*(\d+\.\d+)(?!\.[a-z])(?!\d)[.:]?\s*(.*)$")
_POLICY_RE = re.compile(r"^\s*(\d+)\.(?!\d)\s*(.+)$")

# Watermark / running-header noise on the contents pages.
_SPACED_LETTERS_RE = re.compile(r"^(?:[A-Za-z]\s){1,}[A-Za-z]$")
_SHORT_LOWER_RE = re.compile(r"^[a-z]{1,4}$")
_RUNNING_TITLE = "policies 2026 - analytiverse"

_TOC_HEADING_RATIO = 0.8  # page is contents if >=80% of lines are headings


@dataclass(frozen=True)
class Chunk:
    id: str
    text: str
    policy_no: int
    policy_title: str
    section_id: str
    section_title: str
    page: int
    source: str
    content_hash: str


def _is_noise(line: str) -> bool:
    s = line.strip()
    if not s:
        return True
    if s.lower() == _RUNNING_TITLE:
        return True
    if _SPACED_LETTERS_RE.match(s):
        return True
    if _SHORT_LOWER_RE.match(s):
        return True
    return False


def _classify(line: str) -> tuple[str, str, str] | None:
    """Return ``(level, id, title)`` if ``line`` is a heading, else ``None``."""
    for level, pattern in (("leaf", _LEAF_RE), ("section", _SECTION_RE), ("policy", _POLICY_RE)):
        m = pattern.match(line)
        if not m:
            continue
        title = m.group(2).strip()
        # Reject in-body decimals ("5.5 leaves ...") — real headings are titled.
        if title and not title[0].isupper():
            return None
        return level, m.group(1), title
    return None


def _is_toc_page(lines: list[str]) -> bool:
    content = [ln for ln in lines if not _is_noise(ln)]
    if not content:
        return True
    headings = sum(1 for ln in content if _classify(ln) is not None)
    return headings / len(content) >= _TOC_HEADING_RATIO


def _split_words(words: list[str], size: int, overlap: int) -> list[list[str]]:
    if len(words) <= size:
        return [words]
    step = max(1, size - overlap)
    out: list[list[str]] = []
    i = 0
    while i < len(words):
        out.append(words[i : i + size])
        if i + size >= len(words):
            break
        i += step
    return out


def _render_table(table: list[list[str | None]]) -> str:
    rows = []
    for row in table:
        cells = [(c or "").replace("\n", " ").strip() for c in row]
        if any(cells):
            rows.append(" | ".join(cells))
    return "\n".join(rows)


class _Unit:
    """A heading and the body lines accumulating beneath it."""

    __slots__ = ("level", "id", "title", "body", "page", "policy_no", "policy_title", "section_title")

    def __init__(self, level, id_, title, page, policy_no, policy_title, section_title):
        self.level = level
        self.id = id_
        self.title = title
        self.page = page
        self.policy_no = policy_no
        self.policy_title = policy_title
        self.section_title = section_title
        self.body: list[str] = []


def chunk_pages(pages, settings: Settings, source: str | None = None) -> list[Chunk]:
    """Convert loaded pages into section-aware :class:`Chunk` objects."""
    source = source or settings.source_pdf
    chunks: list[Chunk] = []

    policy_no = 0
    policy_title = ""
    section_nn = ""
    section_title_nn = ""
    unit: _Unit | None = None
    content_started = False

    def flush(u: _Unit | None) -> None:
        if u is None:
            return
        body = "\n".join(line for line in u.body if line.strip())
        if not body.strip():
            return  # heading with no body (e.g. bare policy line) — skip
        breadcrumb = " > ".join(t for t in (u.section_title, u.title) if t) or u.title
        header = f"Policy {u.policy_no}: {u.policy_title}\n[{u.id}] {breadcrumb}".strip()
        words = body.split()
        pieces = _split_words(words, settings.max_chunk_tokens, settings.chunk_overlap)
        for piece in pieces:
            text = f"{header}\n{' '.join(piece)}"
            content_hash = hashlib.sha256(f"{u.id}\n{text}".encode("utf-8")).hexdigest()
            chunks.append(
                Chunk(
                    id=content_hash[:16],
                    text=text,
                    policy_no=u.policy_no,
                    policy_title=u.policy_title,
                    section_id=u.id,
                    section_title=breadcrumb,
                    page=u.page,
                    source=source,
                    content_hash=content_hash,
                )
            )

    for page in pages:
        lines = page.text.splitlines()
        if not content_started and _is_toc_page(lines):
            continue
        content_started = True

        for raw in lines:
            if _is_noise(raw):
                continue
            classified = _classify(raw)
            if classified is None:
                if unit is not None:
                    unit.body.append(raw.strip())
                continue

            flush(unit)
            level, hid, title = classified
            if level == "policy":
                policy_no = int(hid)
                policy_title = title
                section_nn, section_title_nn = "", ""
                unit = _Unit("policy", hid, title, page.page_no, policy_no, policy_title, "")
            elif level == "section":
                section_nn, section_title_nn = hid, title
                unit = _Unit("section", hid, title, page.page_no, policy_no, policy_title, "")
            else:  # leaf
                parent = hid.rsplit(".", 1)[0]
                if parent != section_nn:
                    section_nn, section_title_nn = parent, ""  # leaf without explicit section
                unit = _Unit("leaf", hid, title, page.page_no, policy_no, policy_title, section_title_nn)

        # Tables on this page → standalone chunks tagged to the active section.
        for table in page.tables:
            rendered = _render_table(table)
            if not rendered.strip():
                continue
            sid = section_nn or str(policy_no)
            breadcrumb = section_title_nn or policy_title
            header = f"Policy {policy_no}: {policy_title}\n[{sid}] {breadcrumb} (table)".strip()
            text = f"{header}\n{rendered}"
            content_hash = hashlib.sha256(f"{sid}\n{text}".encode("utf-8")).hexdigest()
            chunks.append(
                Chunk(
                    id=content_hash[:16],
                    text=text,
                    policy_no=policy_no,
                    policy_title=policy_title,
                    section_id=sid,
                    section_title=breadcrumb,
                    page=page.page_no,
                    source=source,
                    content_hash=content_hash,
                )
            )

    flush(unit)
    log_event(_log, "chunked", chunks=len(chunks), source=source)
    return chunks
