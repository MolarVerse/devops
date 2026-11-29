"""Tests for tolerating cursor kinds unknown to the clang bindings."""

import clang.cindex as clang

from devops.cpp.ast.engine import _register_unknown_cursor_kinds


def test_unknown_cursor_kind_becomes_resolvable():
    _register_unknown_cursor_kinds()
    assert clang.CursorKind.from_id(155).name


def test_register_is_idempotent():
    _register_unknown_cursor_kinds()
    _register_unknown_cursor_kinds()
