from pathlib import Path

import pytest

from rag.errors import UnsafePathError
from rag.paths import safe_resolve


def test_safe_resolve_returns_absolute_path_for_in_base_file(tmp_path):
    target = tmp_path / "docs" / "file.pdf"
    target.parent.mkdir(parents=True)
    target.write_text("x")

    resolved = safe_resolve(tmp_path, "docs/file.pdf")

    assert resolved == target.resolve()
    assert resolved.is_absolute()


def test_safe_resolve_accepts_absolute_candidate_inside_base(tmp_path):
    target = tmp_path / "a.txt"
    target.write_text("x")

    assert safe_resolve(tmp_path, target) == target.resolve()


def test_safe_resolve_rejects_parent_traversal(tmp_path):
    with pytest.raises(UnsafePathError):
        safe_resolve(tmp_path / "base", "../escape.txt")


def test_safe_resolve_rejects_absolute_path_outside_base(tmp_path):
    with pytest.raises(UnsafePathError):
        safe_resolve(tmp_path, "/etc/passwd")
