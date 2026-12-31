"""Tests for the NoThrowInConstructor AST check."""

from __future__ import annotations

import typing

import pytest

from devops.cpp.ast.checks.no_throw_in_constructor import NoThrowInConstructor
from devops.cpp.ast.engine import run_ast_checks

if typing.TYPE_CHECKING:
    from pathlib import Path

pytest.importorskip("clang.cindex")

_CHECK = [NoThrowInConstructor()]
_ARGS = ["-std=c++20"]

_DECLS = "struct E { E(int); };\n"


def _diags(code: str, tmp_path: Path) -> list[tuple[int, str]]:
    p = tmp_path / "test.cpp"
    p.write_text(_DECLS + code)
    return [
        (d.line - 1, d.message)
        for d in run_ast_checks(p, p.read_text(), _ARGS, checks=_CHECK)
    ]


def _lines(code: str, tmp_path: Path) -> list[int]:
    return [line for line, _ in _diags(code, tmp_path)]


class TestNoThrowInConstructorFlagged:
    """Throw-expressions written inside a constructor are flagged."""

    def test_throw_in_body_flagged(self, tmp_path: Path) -> None:
        """Test throw in body flagged."""
        code = "struct A { A(int x) { if (x < 0) throw E(1); } };\n"
        diags = _diags(code, tmp_path)
        assert len(diags) == 1
        assert "constructor of 'A'" in diags[0][1]

    def test_throw_in_initializer_list_flagged(self, tmp_path: Path) -> None:
        """Test throw in member initializer list flagged."""
        code = "struct A { A(int x) : v(x > 0 ? x : throw E(1)) {} int v; };\n"
        assert _lines(code, tmp_path) == [1]

    def test_out_of_line_definition_flagged(self, tmp_path: Path) -> None:
        """Test out-of-line constructor definition flagged."""
        code = "struct A { A(); };\nA::A() { throw E(1); }\n"
        assert _lines(code, tmp_path) == [2]

    def test_copy_and_move_constructors_flagged(self, tmp_path: Path) -> None:
        """Test copy and move constructors flagged."""
        code = (
            "struct A {\n  A(const A&) { throw E(1); }\n  A(A&&) { throw E(2); }\n};\n"
        )
        assert _lines(code, tmp_path) == [2, 3]

    def test_rethrow_flagged(self, tmp_path: Path) -> None:
        """Test rethrow inside a constructor try/catch flagged."""
        code = "struct A { A() { try {} catch (...) { throw; } } };\n"
        assert _lines(code, tmp_path) == [1]

    def test_function_try_block_flagged(self, tmp_path: Path) -> None:
        """Test throw in a function-try-block handler flagged."""
        code = "struct A { A() try : v(0) {} catch (...) { throw; } int v; };\n"
        assert _lines(code, tmp_path) == [1]

    def test_constructor_template_flagged(self, tmp_path: Path) -> None:
        """Test constructor template flagged."""
        code = "struct A { template <typename T> A(T) { throw E(1); } };\n"
        assert _lines(code, tmp_path) == [1]

    def test_class_template_constructors_flagged(self, tmp_path: Path) -> None:
        """Test constructors of a class template flagged."""
        code = (
            "template <typename T> struct B {\n"
            "  B();\n"
            "  B(int) { throw E(1); }\n"
            "  template <typename U> B(U, U) { throw E(2); }\n"
            "};\n"
            "template <typename T> B<T>::B() { throw E(3); }\n"
        )
        diags = _diags(code, tmp_path)
        assert [line for line, _ in diags] == [3, 4, 6]
        assert all("constructor of 'B'" in msg for _, msg in diags)

    def test_multiple_throws_each_flagged(self, tmp_path: Path) -> None:
        """Test every throw in one constructor gets its own diagnostic."""
        code = (
            "struct A {\n"
            "  A(int x) {\n"
            "    if (x < 0) throw E(1);\n"
            "    if (x > 9) throw E(2);\n"
            "  }\n"
            "};\n"
        )
        assert _lines(code, tmp_path) == [3, 4]


class TestNoThrowInConstructorAllowed:
    """Throws outside constructors, and code not run during construction."""

    def test_constructor_without_throw_allowed(self, tmp_path: Path) -> None:
        """Test constructor without throw allowed."""
        code = "struct A { A(int x) : v(x) {} int v; };\n"
        assert _diags(code, tmp_path) == []

    def test_throw_in_free_function_allowed(self, tmp_path: Path) -> None:
        """Test throw in free function allowed."""
        code = "void f() { throw E(1); }\n"
        assert _diags(code, tmp_path) == []

    def test_throw_in_member_function_allowed(self, tmp_path: Path) -> None:
        """Test throw in member function and factory allowed."""
        code = (
            "struct A {\n"
            "  static A create(int x) { if (x < 0) throw E(1); return A(x); }\n"
            "  template <typename T> void g(T) { throw E(2); }\n"
            "  ~A() noexcept(false) { throw E(3); }\n"
            "private:\n"
            "  explicit A(int x) noexcept : v(x) {}\n"
            "  int v;\n"
            "};\n"
        )
        assert _diags(code, tmp_path) == []

    def test_throw_in_lambda_allowed(self, tmp_path: Path) -> None:
        """Test throw inside a lambda defined in a constructor allowed."""
        code = "struct A { A() { auto l = [] { throw E(1); }; (void)l; } };\n"
        assert _diags(code, tmp_path) == []

    def test_local_class_reported_once(self, tmp_path: Path) -> None:
        """Test a local class's constructor is reported once, as its own."""
        code = (
            "struct A {\n"
            "  A() {\n"
            "    struct L { L() { throw E(1); } void g() { throw E(2); } };\n"
            "  }\n"
            "};\n"
        )
        diags = _diags(code, tmp_path)
        assert len(diags) == 1
        assert "constructor of 'L'" in diags[0][1]

    def test_declaration_without_body_allowed(self, tmp_path: Path) -> None:
        """Test constructor declarations without a body allowed."""
        code = "struct A { A(); A(int) = delete; A(const A&) = default; };\n"
        assert _diags(code, tmp_path) == []


class TestNoThrowInConstructorCheckId:
    """The check id is correct."""

    def test_check_id(self) -> None:
        """Test check id."""
        assert NoThrowInConstructor().id == "noThrowInConstructor"
