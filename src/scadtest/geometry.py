"""Geometry checks: the capability probe, stage runs and their evaluation (docs/spec.md §5, §8)."""

from __future__ import annotations

import math
import re
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path

from . import openscad
from .compare import DeclarationError, show
from .mesh import EMPTY, Measures, MeshError, measure

EMPTY_MESSAGE = "Current top level object is empty."
_MESSAGE = re.compile(r"(WARNING|ERROR|EXPORT-ERROR|EXPORT-WARNING|DEPRECATED|FONT-WARNING): .*")


class StageError(Exception):
    """A stage that proved nothing: verdict is "error" or "timeout"."""

    def __init__(self, verdict: str, detail: str, lines: list[str] | None = None):
        super().__init__(detail)
        self.verdict, self.detail, self.lines = verdict, detail, lines or []


@dataclass
class GeometryResult:
    passed: bool
    detail: str
    measured: dict[str, object] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)  # from the geometry engine; reported only


# ---- capability probe ----

# Dyadic coordinates on the 2^-20 grid: every engine keeps them exactly (CGAL snaps to 2^-20,
# Manifold relative to model size), yet each needs more than 6 significant digits. So only a
# lossy export fails the probe (research/06).
_PROBE_POINT = (1000 + 2.0**-10, -(7 + 3 * 2.0**-12), 0.5 + 2.0**-20)
_PROBE_SIZE = 2.0**-10
_probe_cache: dict[tuple[str, str | None], str | None] = {}
_probe_lock = threading.Lock()


def probe(binary: openscad.Binary, backend: str | None) -> str | None:
    """None when this binary exports exact ASCII STL, else the reason it does not."""
    key = (binary.path, backend)
    with _probe_lock:
        if key in _probe_cache:
            return _probe_cache[key]
        x, y, z = (repr(c) for c in _PROBE_POINT)
        with tempfile.TemporaryDirectory(prefix="scadtest-probe-") as tmp:
            src = Path(tmp) / "probe.scad"
            src.write_text(f"translate([{x}, {y}, {z}]) cube({_PROBE_SIZE!r});\n", encoding="utf-8")
            result = openscad.run(binary, src, {}, backend=backend, timeout=120, export="stl")
        reason: str | None = None
        if result.returncode != 0 or result.exported is None:
            reason = f"the probe export failed (status {result.returncode})"
        else:
            try:
                m = measure(result.exported)
            except MeshError as e:
                reason = f"the probe export could not be read: {e}"
            else:
                want = _PROBE_POINT
                if m.bbox_min != want:
                    reason = (
                        f"{binary.version} exports inexact coordinates: {m.bbox_min} for {want}"
                    )
        _probe_cache[key] = reason
        return reason


# ---- declarations ----


def _number(v: object, name: str, *, positive: bool = False) -> float:
    if not (isinstance(v, float) and math.isfinite(v) and v >= 0 and (v > 0 or not positive)):
        need = "> 0" if positive else ">= 0"
        raise DeclarationError(f"{name} must be a finite number {need}, got {show(v)}")
    return v


def _f(v: object) -> float:
    """A field validate() has already checked is a number."""
    assert isinstance(v, float)
    return v


def stages_for(pred: str) -> tuple[str, ...]:
    return ("a",) if pred in ("render", "measure") else ("a", "b", "ab")


def validate(fields: tuple[object, ...]) -> tuple[str, str]:
    """Check a geom record's arguments; return (predicate, name). Raises DeclarationError."""
    if (
        len(fields) < 2
        or not isinstance(fields[0], str)
        or not isinstance(fields[1], str)
        or not fields[1]
    ):
        raise DeclarationError(f"malformed geometry record {fields!r}")
    pred, name, args = fields[0], fields[1], fields[2:]
    if pred == "render":
        if args:
            raise DeclarationError("malformed st_render record")
    elif pred == "measure":
        if len(args) != 6:
            raise DeclarationError("malformed st_measure record")
        volume, vol_tol, size, len_tol, shells, closed = args
        if volume is not None:
            _number(volume, "volume")
            _number(vol_tol, "vol_tol")
        if size is not None:
            if not (isinstance(size, list) and len(size) == 3):
                raise DeclarationError(f"size must be [dx, dy, dz], got {show(size)}")
            for i, s in enumerate(size):
                _number(s, f"size[{i}]")
            _number(len_tol, "len_tol")
        if shells is not None:
            n = _number(shells, "shells")
            if n != int(n):
                raise DeclarationError(f"shells must be a whole number, got {show(shells)}")
        if not isinstance(closed, bool):
            raise DeclarationError(f"closed must be true or false, got {show(closed)}")
        if volume is None and size is None and shells is None and not closed:
            raise DeclarationError("st_measure states nothing to check")
    elif pred == "disjoint":
        if len(args) != 1:
            raise DeclarationError("malformed st_disjoint record")
        _number(args[0], "vol_tol")
    elif pred == "overlap":
        if len(args) != 1:
            raise DeclarationError("malformed st_overlap record")
        _number(args[0], "min_volume", positive=True)
    elif pred == "clearance":
        if len(args) != 2:
            raise DeclarationError("malformed st_clearance record")
        _number(args[0], "gap", positive=True)
        _number(args[1], "vol_tol")
    else:
        raise DeclarationError(f"unknown geometry check {pred!r}")
    return pred, name


# ---- stages ----


def judge_stage(result: openscad.RunResult, stage: str) -> tuple[Measures, list[str]]:
    """Measures of one stage's export, and the engine warnings it printed."""
    if result.timed_out:
        raise StageError("timeout", f"stage {stage}: killed at the deadline")
    lines = [
        ln for ln in (result.stderr + "\n" + result.stdout).splitlines() if _MESSAGE.fullmatch(ln)
    ]
    errors = [ln for ln in lines if ln.startswith(("ERROR", "EXPORT-ERROR"))]
    if errors:
        # An error that leaves geometry still exports it on 2026 builds (F4): never measure it.
        raise StageError("error", f"stage {stage}: OpenSCAD reported an error", errors)
    warnings = [ln for ln in lines if not ln.startswith(("ERROR", "EXPORT-ERROR"))]
    output = result.stdout + result.stderr
    if result.returncode == 0 and result.exported is not None:
        try:
            return measure(result.exported), warnings
        except MeshError as e:
            raise StageError("error", f"stage {stage}: unreadable export: {e}") from e
    if result.returncode == 1 and result.exported is None and EMPTY_MESSAGE in output:
        return EMPTY, warnings
    raise StageError(
        "error", f"stage {stage}: openscad exited with status {result.returncode}", lines
    )


def _operand(m: Measures, label: str) -> None:
    if m.empty:
        raise StageError("error", f"part {label} is empty")
    if not m.closed:
        raise StageError("error", f"part {label} is not closed")


def _fmt(v: float) -> str:
    return show(float(v))


def evaluate(fields: tuple[object, ...], stages: dict[str, Measures]) -> GeometryResult:
    """Judge a validated geometry check from its measured stages."""
    pred, args = fields[0], fields[2:]
    if pred in ("render", "measure"):
        m = stages["a"]
        measured: dict[str, object] = {
            "volume": m.volume,
            "size": list(m.size),
            "shells": float(m.shells),
            "closed": m.closed,
            "triangles": float(m.triangles),
        }
        if m.empty:
            return GeometryResult(False, "the part is empty", measured)
        problems: list[str] = []
        if pred == "render":
            if not m.closed:
                problems.append("the part is not closed")
        else:
            volume, vol_tol, size, len_tol, shells, closed = args
            if volume is not None and abs(m.volume - _f(volume)) > _f(vol_tol):
                problems.append(
                    f"volume {_fmt(m.volume)}, expected {_fmt(_f(volume))} ± {_fmt(_f(vol_tol))}"
                )
            if isinstance(size, list):
                for axis, got, want in zip("xyz", m.size, size, strict=True):
                    want_f, tol_f = _f(want), _f(len_tol)
                    if abs(got - want_f) > tol_f:
                        problems.append(
                            f"size {axis} {_fmt(got)}, expected {_fmt(want_f)} ± {_fmt(tol_f)}"
                        )
            if shells is not None and m.shells != _f(shells):
                problems.append(f"{m.shells} shells, expected {int(_f(shells))}")
            if closed and not m.closed:
                problems.append("the part is not closed")
        return GeometryResult(not problems, "; ".join(problems), measured)

    _operand(stages["a"], "A")
    _operand(stages["b"], "B")
    v = stages["ab"].volume
    measured = {"volume_a": stages["a"].volume, "volume_b": stages["b"].volume, "overlap": v}
    if pred == "disjoint":
        tol = _f(args[0])
        ok = v <= tol
        return GeometryResult(ok, "" if ok else f"overlap {_fmt(v)}, allowed {_fmt(tol)}", measured)
    if pred == "overlap":
        need = _f(args[0])
        ok = v >= need
        return GeometryResult(ok, "" if ok else f"overlap {_fmt(v)}, needed {_fmt(need)}", measured)
    gap, tol = _f(args[0]), _f(args[1])
    ok = v <= tol
    detail = "" if ok else f"overlap {_fmt(v)} with B grown by {_fmt(gap)}, allowed {_fmt(tol)}"
    return GeometryResult(ok, detail, measured)
