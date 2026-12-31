"""Flag throw-expressions written inside a constructor.

Every ``throw`` expression that appears lexically inside a constructor
definition — in its member initializer list, its body, or the handlers of a
function-try-block — is reported, including a bare rethrow (``throw;``) and
a ``throw`` inside a ``try``/``catch`` within the constructor. This covers
every kind of constructor (default, copy, move, converting, constructor
templates) whether it is defined in the class or out of line.

Construction that can fail belongs in a factory function returning an
error value (e.g. ``static std::expected<Foo, Error> create(...)``) that
does the fallible work first and then calls a constructor that cannot fail.

Only a literal ``throw`` written in the constructor itself is flagged:
calls to other functions that may throw (``.at()``, a helper, a member's
own constructor, an allocation) are not traced into. The bodies of lambdas
and of local classes defined inside a constructor are skipped, since they
are not executed as part of the construction itself (a local class's own
constructors are checked when they are visited).

To disable this check for a project set::

    [cpp]
    ast_check_disabled_ids = ["noThrowInConstructor"]
"""

from __future__ import annotations

import typing

import clang.cindex as clang

from devops.cpp.ast.base import Check, Diagnostic

if typing.TYPE_CHECKING:
    from collections.abc import Iterator

# Semantic parents a constructor template can be declared in.
_CLASS_KINDS = frozenset(
    (
        clang.CursorKind.CLASS_DECL,
        clang.CursorKind.STRUCT_DECL,
        clang.CursorKind.CLASS_TEMPLATE,
        clang.CursorKind.CLASS_TEMPLATE_PARTIAL_SPECIALIZATION,
    )
)

# Subtrees inside a constructor whose code does not run as part of the
# construction: lambda bodies, and local classes (whose own constructors are
# visited and checked separately by the shared walk).
_SKIPPED_KINDS = _CLASS_KINDS | frozenset(
    (
        clang.CursorKind.LAMBDA_EXPR,
        clang.CursorKind.UNION_DECL,
    )
)


class NoThrowInConstructor(Check):
    """Flag ``throw`` expressions inside a constructor definition."""

    id = "noThrowInConstructor"

    def visit(self, cursor: clang.Cursor, filename: str) -> list[Diagnostic]:
        """Flag every throw-expression inside a constructor definition.

        Parameters
        ----------
        cursor: clang.Cursor
            The AST node currently being visited.
        filename: str
            Path of the file being checked.

        Returns
        -------
        list[Diagnostic]
            One diagnostic per ``throw`` expression found inside `cursor`,
            if `cursor` is a constructor definition; otherwise an empty
            list.

        """
        if not _is_constructor(cursor) or not cursor.is_definition():
            return []

        class_name = _strip_template_args(cursor.semantic_parent.spelling)
        return [
            self._make_diagnostic(throw_expr, class_name, filename)
            for throw_expr in _throw_exprs(cursor)
        ]

    def _make_diagnostic(
        self, throw_expr: clang.Cursor, class_name: str, filename: str
    ) -> Diagnostic:
        """Build the diagnostic for one flagged throw-expression.

        Parameters
        ----------
        throw_expr: clang.Cursor
            The `CXX_THROW_EXPR` cursor to report.
        class_name: str
            Name of the class whose constructor contains the throw.
        filename: str
            Path of the file being checked.

        Returns
        -------
        Diagnostic
            The diagnostic for `throw_expr`.

        """
        loc = throw_expr.location
        return Diagnostic(
            file=filename,
            line=loc.line,
            column=loc.column,
            message=(
                f"do not throw inside a constructor of '{class_name}' — do the "
                "fallible work in a factory function (e.g. returning "
                "std::expected) and keep the constructor non-throwing"
            ),
            check_id=self.id,
            severity="style",
        )


def _is_constructor(cursor: clang.Cursor) -> bool:
    """Check whether `cursor` declares a constructor or constructor template.

    Parameters
    ----------
    cursor: clang.Cursor
        The cursor to inspect.

    Returns
    -------
    bool
        True for a ``CONSTRUCTOR`` cursor, or a ``FUNCTION_TEMPLATE`` whose
        name matches the class it is a member of.

    """
    if cursor.kind == clang.CursorKind.CONSTRUCTOR:
        return True
    if cursor.kind != clang.CursorKind.FUNCTION_TEMPLATE:
        return False

    parent = cursor.semantic_parent
    if parent is None or parent.kind not in _CLASS_KINDS:
        return False
    return _strip_template_args(cursor.spelling) == _strip_template_args(
        parent.spelling
    )


def _strip_template_args(name: str) -> str:
    """Drop a trailing template argument list, e.g. ``B<T>`` -> ``B``.

    Parameters
    ----------
    name: str
        A class or constructor spelling as libclang reports it.

    Returns
    -------
    str
        `name` without anything from the first ``<`` on.

    """
    return name.split("<", 1)[0]


def _throw_exprs(cursor: clang.Cursor) -> Iterator[clang.Cursor]:
    """Yield every throw-expression under `cursor`, skipping lambdas/classes.

    Parameters
    ----------
    cursor: clang.Cursor
        The constructor whose subtree is searched.

    Yields
    ------
    clang.Cursor
        Each ``CXX_THROW_EXPR`` cursor, in source order.

    """
    for child in cursor.get_children():
        if child.kind in _SKIPPED_KINDS:
            continue
        if child.kind == clang.CursorKind.CXX_THROW_EXPR:
            yield child
        yield from _throw_exprs(child)
