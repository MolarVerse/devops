"""Tests for tolerating cursor kinds unknown to the clang bindings."""

from __future__ import annotations

import pytest

from devops.cpp.ast.engine import _register_unknown_cursor_kinds

clang = pytest.importorskip("clang.cindex")


def test_unknown_cursor_kind_becomes_resolvable() -> None:
    """A kind id missing from the bindings resolves after registration."""
    _register_unknown_cursor_kinds()
    assert clang.CursorKind.from_id(155).name


def test_register_is_idempotent() -> None:
    """Registering repeatedly does not raise."""
    _register_unknown_cursor_kinds()
    _register_unknown_cursor_kinds()
