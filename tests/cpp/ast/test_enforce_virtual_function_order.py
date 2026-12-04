"""Tests for the EnforceVirtualFunctionOrder AST check."""

from __future__ import annotations

import typing

import pytest

from devops.cpp.ast.checks.enforce_virtual_function_order import (
    EnforceVirtualFunctionOrder,
)
from devops.cpp.ast.engine import run_ast_checks

if typing.TYPE_CHECKING:
    from pathlib import Path

pytest.importorskip("clang.cindex")

_CHECK = [EnforceVirtualFunctionOrder()]
_ARGS = ["-std=c++17"]


def _diags(code: str, tmp_path: Path) -> list[str]:
    p = tmp_path / "test.cpp"
    p.write_text(code)
    return [d.message for d in run_ast_checks(p, code, _ARGS, checks=_CHECK)]


class TestAllowed:
    """Correctly ordered classes are not flagged."""

    def test_correct_order(self, tmp_path: Path) -> None:
        """Test pure virtual, virtual, normal order."""
        code = (
            "struct B { virtual ~B(); virtual void a() = 0; };\n"
            "struct C : B {\n"
            "    virtual void p() = 0;\n"
            "    virtual void v();\n"
            "    void a() override;\n"
            "    void n();\n"
            "};\n"
        )
        assert _diags(code, tmp_path) == []

    def test_ctor_dtor_ignored(self, tmp_path: Path) -> None:
        """Test constructors/destructors do not affect ordering."""
        code = (
            "struct C {\n"
            "    C();\n"
            "    void n();\n"
            "    virtual ~C();\n"
            "    void m();\n"
            "};\n"
        )
        assert _diags(code, tmp_path) == []

    def test_access_levels_independent(self, tmp_path: Path) -> None:
        """Test each access level is ordered independently."""
        code = (
            "class C {\n"
            "public:\n"
            "    void n();\n"
            "private:\n"
            "    virtual void p() = 0;\n"
            "};\n"
        )
        assert _diags(code, tmp_path) == []


class TestFlagged:
    """Misordered functions are flagged."""

    def test_virtual_after_normal(self, tmp_path: Path) -> None:
        """Test virtual after normal is flagged."""
        code = "struct C {\n    void n();\n    virtual void v();\n};\n"
        msgs = _diags(code, tmp_path)
        assert len(msgs) == 1
        assert "a virtual function 'v'" in msgs[0]

    def test_pure_virtual_after_virtual(self, tmp_path: Path) -> None:
        """Test pure virtual after virtual is flagged."""
        code = "struct C {\n    virtual void v();\n    virtual void p() = 0;\n};\n"
        msgs = _diags(code, tmp_path)
        assert len(msgs) == 1
        assert "a pure virtual function 'p'" in msgs[0]

    def test_override_counts_as_virtual(self, tmp_path: Path) -> None:
        """Test an override after a normal function is flagged."""
        code = (
            "struct B { virtual void f(); };\n"
            "struct C : B {\n    void n();\n    void f() override;\n};\n"
        )
        assert len(_diags(code, tmp_path)) == 1

    def test_template_class(self, tmp_path: Path) -> None:
        """Test class templates are checked."""
        code = (
            "template <typename T>\nstruct C {\n"
            "    void n();\n    virtual void p() = 0;\n};\n"
        )
        assert len(_diags(code, tmp_path)) == 1
