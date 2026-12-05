"""Comparison semantics for value checks (docs/spec.md §4).

Equality follows OpenSCAD's: types are strict (true is not 1), undef equals only undef,
lists compare element by element and must have the same length, numbers compare exactly
as doubles (-0 == 0, nan equals nothing).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .protocol import Unsupported, Value


class DeclarationError(ValueError):
    """A check written so that it cannot be evaluated: never a pass, never a fail."""


@dataclass(frozen=True)
class Outcome:
    passed: bool
    detail: str = ""  # where and how the values differ; empty on a pass


def show(v: Value) -> str:
    """A value as OpenSCAD would write it, with numbers in shortest round-trip form."""
    if v is None:
        return "undef"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        if math.isnan(v):
            return "nan"
        if math.isinf(v):
            return "inf" if v > 0 else "-inf"
        return repr(v).removesuffix(".0") if v.is_integer() and abs(v) < 1e16 else repr(v)
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if isinstance(v, list):
        return "[" + ", ".join(show(x) for x in v) + "]"
    return str(v)


def _type(v: Value) -> str:
    if v is None:
        return "undef"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, float):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "list"
    return "unsupported"


def _check_supported(v: Value, role: str) -> None:
    if isinstance(v, Unsupported):
        raise DeclarationError(f"{role} is a {v.type}, which checks do not support")
    if isinstance(v, list):
        for x in v:
            _check_supported(x, role)


def _where(path: str) -> str:
    return f"at {path}: " if path else ""


def _diff(a: Value, e: Value, path: str, number_ok) -> str:
    """Return a description of the first difference, or "" if there is none."""
    ta, te = _type(a), _type(e)
    if ta != te:
        return f"{_where(path)}{show(a)} ({ta}), expected {show(e)} ({te})"
    if isinstance(a, list) and isinstance(e, list):
        if len(a) != len(e):
            return f"{_where(path)}length {len(a)}, expected {len(e)}"
        for i, (x, y) in enumerate(zip(a, e, strict=True)):
            d = _diff(x, y, f"{path}[{i}]", number_ok)
            if d:
                return d
        return ""
    if isinstance(a, float) and isinstance(e, float):
        return (
            ""
            if number_ok(a, e)
            else f"{_where(path)}{show(a)}, expected {show(e)}"
            + (f" (difference {show(a - e)})" if math.isfinite(a) and math.isfinite(e) else "")
        )
    return "" if a == e else f"{_where(path)}{show(a)}, expected {show(e)}"


def _exact(a: float, e: float) -> bool:
    return a == e


def eq(actual: Value, expected: Value) -> Outcome:
    _check_supported(actual, "the actual value")
    _check_supported(expected, "the expected value")
    d = _diff(actual, expected, "", _exact)
    return Outcome(not d, d)


def _tolerance(v: Value, name: str) -> float:
    if not isinstance(v, float) or isinstance(v, bool) or not math.isfinite(v) or v < 0:
        raise DeclarationError(f"{name} must be a finite number >= 0, got {show(v)}")
    return v


def approx(actual: Value, expected: Value, abs_tol: Value, rel_tol: Value) -> Outcome:
    _check_supported(actual, "the actual value")
    _check_supported(expected, "the expected value")
    a_tol, r_tol = _tolerance(abs_tol, "abs"), _tolerance(rel_tol, "rel")
    if a_tol == 0 and r_tol == 0:
        raise DeclarationError("st_approx needs abs > 0 or rel > 0; use st_eq for exact equality")

    def close(a: float, e: float) -> bool:
        if math.isnan(a) or math.isnan(e):
            return False
        if math.isinf(a) or math.isinf(e):
            return a == e
        return abs(a - e) <= max(a_tol, r_tol * abs(e))

    d = _diff(actual, expected, "", close)
    return Outcome(not d, d)


def is_true(value: Value) -> Outcome:
    _check_supported(value, "the value")
    return Outcome(True) if value is True else Outcome(False, f"{show(value)}, expected true")
