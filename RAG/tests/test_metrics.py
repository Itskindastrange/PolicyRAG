from metrics import (
    citation_includes,
    coverage,
    hit_at_k,
    mrr,
    numbers_present,
    policy_of,
    substrings_present,
)


def test_hit_at_k_alternatives():
    assert hit_at_k(["4.2.a", "9.9", "4.1.b"], ["4.1.b", "4.2.a"], k=3) == 1.0
    assert hit_at_k(["9.9", "8.8"], ["4.1.b"], k=3) == 0.0
    assert hit_at_k(["4.1.b", "9.9"], ["4.1.b"], k=1) == 1.0
    assert hit_at_k(["9.9", "4.1.b"], ["4.1.b"], k=1) == 0.0  # not in top-1


def test_mrr():
    assert mrr(["9.9", "4.1.b", "x"], ["4.1.b"]) == 0.5
    assert mrr(["4.1.b"], ["4.1.b"]) == 1.0
    assert mrr(["a", "b"], ["z"]) == 0.0


def test_numbers_present_is_digit_boundary_matched():
    assert numbers_present("maternity leave of 60 days", [60]) is True
    assert numbers_present("paid for 3 working days", [3]) is True
    assert numbers_present("only 22 leaves", [22, 99]) is False
    # Incidental/embedded digits must NOT satisfy the metric:
    assert numbers_present("settlement in 300 days", [30]) is False
    assert numbers_present("see section 13", [3]) is False
    assert numbers_present("Three (03) days", [3]) is False


def test_substrings_present_alternatives():
    assert substrings_present("paid twice (2x) the wage", ["2x", "twice"]) is True
    assert substrings_present("paid double", ["2x", "twice"]) is False


def test_citation_includes():
    assert citation_includes(["4.1.b"], ["4.1.b", "4.2.a"]) is True
    assert citation_includes(["7.1.a"], ["4.1.b"]) is False


def test_policy_of_and_coverage():
    assert policy_of("4.2.b") == 4
    assert policy_of("7") == 7
    assert coverage([["1.1.a"], ["4.1.b", "4.2.a"], ["7.1.b"]]) == 3
