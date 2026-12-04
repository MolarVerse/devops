"""Enforce an order of pure virtual, virtual and normal member functions.

Within each access level (public / protected / private) of a single
class/struct/union body (including templates), member functions must be
grouped in exactly this order:

1. pure virtual functions (``virtual void f() = 0;``)
2. virtual functions (``virtual void f();`` and ``void f() override;``)
3. normal (non-virtual) functions

Constructors and destructors are not classified: they are ignored and
neither need to fit anywhere in particular nor reset the sequence.
Member variables, nested types, ``using`` declarations and the like are
ignored as well. Only declarations that lexically appear inside the class
body are considered.

To disable this check entirely for a project set::

    [cpp]
    ast_check_disabled_ids = ["virtualFunctionOrder"]
"""

from __future__ import annotations

import clang.cindex as clang

from devops.cpp.ast.base import Check, Diagnostic

_RECORD_KINDS = frozenset(
    (
        clang.CursorKind.CLASS_DECL,
        clang.CursorKind.STRUCT_DECL,
        clang.CursorKind.UNION_DECL,
        clang.CursorKind.CLASS_TEMPLATE,
        clang.CursorKind.CLASS_TEMPLATE_PARTIAL_SPECIALIZATION,
    )
)

# Only these can be virtual; constructors/destructors are deliberately left out.
_FUNCTION_KINDS = frozenset(
    (clang.CursorKind.CXX_METHOD, clang.CursorKind.CONVERSION_FUNCTION)
)

_LABELS = ("a pure virtual", "a virtual", "a normal")


def _rank(cursor: clang.Cursor) -> int:
    """Classify a member function as pure virtual (0), virtual (1) or normal (2).

    Parameters
    ----------
    cursor: clang.Cursor
        A member function cursor.

    Returns
    -------
    int
        The ordering rank of the function.

    """
    if cursor.is_pure_virtual_method():
        return 0
    if cursor.is_virtual_method():
        return 1
    return 2


class EnforceVirtualFunctionOrder(Check):
    """Flag member functions declared out of pure virtual/virtual/normal order."""

    id = "virtualFunctionOrder"

    def visit(self, cursor: clang.Cursor, filename: str) -> list[Diagnostic]:
        """Check the order of one record's member functions per access level.

        Parameters
        ----------
        cursor: clang.Cursor
            The AST node currently being visited.
        filename: str
            Path of the file being checked.

        Returns
        -------
        list[Diagnostic]
            One diagnostic per function declared after a function of a
            later category within the same access level.

        """
        if cursor.kind not in _RECORD_KINDS:
            return []

        diagnostics: list[Diagnostic] = []
        highest: dict[clang.AccessSpecifier, int] = {}
        for child in cursor.get_children():
            if child.kind not in _FUNCTION_KINDS:
                continue

            rank = _rank(child)
            seen = highest.get(child.access_specifier, -1)
            if rank < seen:
                loc = child.location
                diagnostics.append(
                    Diagnostic(
                        file=filename,
                        line=loc.line,
                        column=loc.column,
                        message=(
                            f"{_LABELS[rank]} function '{child.spelling}' is "
                            f"declared after {_LABELS[seen]} function — within "
                            "each access level, declare pure virtual functions "
                            "first, then virtual functions, then normal "
                            "functions"
                        ),
                        check_id=self.id,
                        severity="style",
                    )
                )
                continue
            highest[child.access_specifier] = rank

        return diagnostics
