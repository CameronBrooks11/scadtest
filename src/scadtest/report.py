"""Human and JSON reports (docs/spec.md §10)."""

from __future__ import annotations

import json
import math
import re
from collections import Counter

from . import __version__
from .compare import show
from .openscad import Binary
from .protocol import PREFIX, Unsupported
from .runner import VERDICTS, CaseResult

_LIB_FRAME = re.compile(r"in file (?:.*/)?scadtest\.scad, line \d+$")
_LABEL = {
    "pass": "PASS",
    "fail": "FAIL",
    "error": "ERROR",
    "incomplete": "INCOMPLETE",
    "timeout": "TIMEOUT",
    "unsupported": "UNSUPPORTED",
}


def human(results: list[CaseResult], binary: Binary, elapsed: float) -> str:
    lines = [f"scadtest {__version__} with {binary.version} ({binary.path})", ""]
    for r in results:
        n = len(r.checks)
        suffix = f" ({n} check{'s' if n != 1 else ''})" if r.verdict == "pass" and n else ""
        lines.append(f"{_LABEL[r.verdict]:<10} {r.id}{suffix}")
        if r.verdict == "pass":
            continue
        if r.detail:
            lines.append(f"           {r.detail}")
        for c in r.checks:
            if not c.passed:
                lines.append(f"           check {c.name!r} ({c.op}): {c.detail}")
        for m in r.messages:
            if m.kind == "trace" and _LIB_FRAME.search(m.text):
                continue  # frames inside scadtest.scad say nothing about the test
            if m.kind in ("error", "warning", "other", "trace", "note"):
                for i, text in enumerate(m.line().splitlines() or [""]):
                    lines.append(f"           {'| ' if i else '> '}{text}")
        for o in r.output:
            lines.append(f"           echo: {o}")
    counts = Counter(r.verdict for r in results)
    summary = ", ".join(f"{counts[v]} {v}" for v in VERDICTS if counts[v])
    lines += ["", f"{summary or 'nothing ran'} in {elapsed:.1f} s"]
    return "\n".join(lines)


def _exact(v: float) -> str:
    if math.isnan(v):
        return "nan"
    if math.isinf(v):
        return "inf" if v > 0 else "-inf"
    if v == 0:
        return "-0" if math.copysign(1, v) < 0 else "0p0"
    num, den = v.as_integer_ratio()
    return f"{num}p-{den.bit_length() - 1}" if den > 1 else f"{num}p0"


def json_value(v: object) -> object:
    """A decoded value as standard JSON: numbers as {"exact", "approx"}, never bare NaN."""
    if v is None or isinstance(v, bool | str):
        return v
    if isinstance(v, float):
        return {"exact": _exact(v), "approx": show(v)}
    if isinstance(v, list):
        return [json_value(x) for x in v]
    if isinstance(v, dict):
        return {str(k): json_value(x) for k, x in v.items()}
    if isinstance(v, Unsupported):
        return {"unsupported": v.type}
    return str(v)


def to_json(results: list[CaseResult], binary: Binary, backend: str | None) -> str:
    doc = {
        "scadtest": __version__,
        "protocol": PREFIX,
        "openscad": {"path": binary.path, "version": binary.version, "backend": backend},
        "summary": {v: sum(1 for r in results if r.verdict == v) for v in VERDICTS},
        "cases": [
            {
                "file": r.file,
                "case": r.case,
                "verdict": r.verdict,
                "detail": r.detail,
                "checks": [
                    {
                        "name": c.name,
                        "op": c.op,
                        "passed": c.passed,
                        "detail": c.detail,
                        "actual": json_value(c.actual),
                        "expected": json_value(c.expected),
                        "measured": json_value(c.measured),
                    }
                    for c in r.checks
                ],
                "messages": [{"kind": m.kind, "text": m.line()} for m in r.messages],
                "output": r.output,
            }
            for r in results
        ],
    }
    return json.dumps(doc, indent=2, allow_nan=False, ensure_ascii=False)
