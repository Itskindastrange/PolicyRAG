"""Pure metric functions for the evaluation harness.

All functions are side-effect free and operate on plain values so they can be
unit-tested without a model or a vector store.
"""

from __future__ import annotations


def hit_at_k(retrieved: list[str], expected: list[str], k: int) -> float:
    """1.0 if any expected section id appears in the top-k retrieved, else 0.0.

    Expected sections are treated as alternatives (a question may be answerable
    from any of several sections), so a single match counts as a hit.
    """
    top = set(retrieved[:k])
    return 1.0 if any(e in top for e in expected) else 0.0


def mrr(retrieved: list[str], expected: list[str]) -> float:
    """Reciprocal rank of the first expected section id in ``retrieved``."""
    expected_set = set(expected)
    for i, sid in enumerate(retrieved, start=1):
        if sid in expected_set:
            return 1.0 / i
    return 0.0


def numbers_present(text: str, numbers: list) -> bool:
    """True if every expected number appears as a substring of ``text``."""
    t = text.lower()
    return all(str(n).lower() in t for n in numbers)


def substrings_present(text: str, substrings: list[str]) -> bool:
    """True if any expected substring appears in ``text`` (alternatives)."""
    t = text.lower()
    return any(s.lower() in t for s in substrings)


def citation_includes(cited: list[str], expected: list[str]) -> bool:
    """True if any expected section id is among the answer's citations."""
    cited_set = set(cited)
    return any(e in cited_set for e in expected)


def policy_of(section_id: str) -> int:
    """Leading policy number of a section id (``"4.2.b"`` → ``4``)."""
    try:
        return int(section_id.split(".", 1)[0])
    except (ValueError, AttributeError):
        return 0


def coverage(expected_sections_per_case: list[list[str]]) -> int:
    """Count of distinct policies referenced across answerable cases."""
    policies = set()
    for sections in expected_sections_per_case:
        for sid in sections:
            policies.add(policy_of(sid))
    policies.discard(0)
    return len(policies)
