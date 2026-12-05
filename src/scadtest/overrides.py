"""set=: top-level variables overridden for one case (docs/spec.md §7.5)."""

from __future__ import annotations

import math
import re

from .compare import DeclarationError, show
from .openscad import scad_string
from .protocol import Unsupported

Defines = tuple[tuple[str, str], ...]  # (name, OpenSCAD source) pairs, in set order

# A top-level assignment in an .ast export: column 0, "name = ". Bodies of modules, functions
# and blocks are indented, and strings stay escaped, so nothing else starts a line this way.
_ASSIGNMENT = re.compile(r"(\$?[A-Za-z0-9_]+) = ")


def assigned_names(ast: str) -> frozenset[str]:
    """Names assigned at the top level of an .ast export, included files inlined."""
    return frozenset(m.group(1) for line in ast.splitlines() if (m := _ASSIGNMENT.match(line)))


def literal(value: object) -> str:
    """value as OpenSCAD source that evaluates to exactly value."""
    if value is None:
        return "undef"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        if math.isnan(value):
            return "0/0"
        if math.isinf(value):
            return "1/0" if value > 0 else "-1/0"
        return repr(value)  # shortest round-trip form, which OpenSCAD parses exactly
    if isinstance(value, str):
        return scad_string(value)
    if isinstance(value, list):
        return "[" + ", ".join(literal(v) for v in value) + "]"
    kind = value.type if isinstance(value, Unsupported) else type(value).__name__
    raise DeclarationError(f"a value of type {kind} cannot be passed with -D")


def pairs(set_: object) -> list[tuple[str, object]]:
    """The shape of a set= argument: [[name, value], ...] with distinct, unreserved names."""
    if not isinstance(set_, list):
        raise DeclarationError(f"set must be a list of [name, value] pairs, got {show(set_)}")
    out: list[tuple[str, object]] = []
    for item in set_:
        if not (isinstance(item, list) and len(item) == 2 and isinstance(item[0], str)):
            raise DeclarationError(f"set entry {show(item)} is not a [name, value] pair")
        name = item[0]
        if name.startswith("$st_"):
            raise DeclarationError(f"set cannot change {name!r}: $st_ names are scadtest's")
        if any(n == name for n, _ in out):
            raise DeclarationError(f"set names {name!r} twice")
        out.append((name, item[1]))
    return out


def defines(set_: object, assigned: frozenset[str]) -> Defines:
    """-D pairs for a set= argument. Every name must be in assigned: OpenSCAD silently ignores
    an unknown -D name, so a typo would otherwise test the default."""
    out: list[tuple[str, str]] = []
    for name, value in pairs(set_):
        if name not in assigned:
            raise DeclarationError(
                f"set: {name!r} is not assigned at the top level of the file or a file it includes"
            )
        try:
            out.append((name, literal(value)))
        except DeclarationError as e:
            raise DeclarationError(f"set: {name!r}: {e}") from e
    return tuple(out)
