"""Unit tests for mesh measurement and geometry-check logic; no OpenSCAD needed."""

from __future__ import annotations

import pytest

from scadtest import geometry
from scadtest.compare import DeclarationError
from scadtest.mesh import EMPTY, MeshError, measure
from scadtest.openscad import RunResult

# A unit cube as OpenSCAD writes it: 12 outward-facing triangles.
_FACES = [
    ((0, 0, 0), (0, 1, 0), (1, 1, 0)), ((0, 0, 0), (1, 1, 0), (1, 0, 0)),
    ((0, 0, 1), (1, 0, 1), (1, 1, 1)), ((0, 0, 1), (1, 1, 1), (0, 1, 1)),
    ((0, 0, 0), (1, 0, 0), (1, 0, 1)), ((0, 0, 0), (1, 0, 1), (0, 0, 1)),
    ((0, 1, 0), (0, 1, 1), (1, 1, 1)), ((0, 1, 0), (1, 1, 1), (1, 1, 0)),
    ((0, 0, 0), (0, 0, 1), (0, 1, 1)), ((0, 0, 0), (0, 1, 1), (0, 1, 0)),
    ((1, 0, 0), (1, 1, 0), (1, 1, 1)), ((1, 0, 0), (1, 1, 1), (1, 0, 1)),
]  # fmt: skip


def stl(*cubes: tuple[float, float, float, float], drop: int = 0, flip: bool = False) -> str:
    """ASCII STL of cubes (x, y, z, side); drop removes triangles, flip inverts the last cube."""
    out = ["solid OpenSCAD_Model"]
    tris = []
    for n, (x, y, z, s) in enumerate(cubes):
        for face in _FACES:
            pts = [(x + a * s, y + b * s, z + c * s) for a, b, c in face]
            if flip and n == len(cubes) - 1:
                pts.reverse()
            tris.append(pts)
    for pts in tris[: len(tris) - drop]:
        out += ["  facet normal 0 0 0", "    outer loop"]
        out += [f"      vertex {p[0]!r} {p[1]!r} {p[2]!r}" for p in pts]
        out += ["    endloop", "  endfacet"]
    out.append("endsolid OpenSCAD_Model")
    return "\n".join(out) + "\n"


def test_measure_cube() -> None:
    m = measure(stl((0.0, 0.0, 0.0, 10.0)))
    assert (m.triangles, m.volume, m.size, m.shells, m.closed) == (
        12,
        1000.0,
        (10.0, 10.0, 10.0),
        1,
        True,
    )
    assert (m.bbox_min, m.bbox_max) == ((0.0, 0.0, 0.0), (10.0, 10.0, 10.0))


def test_measure_far_from_origin_is_exact() -> None:
    m = measure(stl((1e6, -1e6, 1e6, 0.5)))
    assert m.volume == 0.125


def test_two_cubes_are_two_shells() -> None:
    m = measure(stl((0.0, 0.0, 0.0, 1.0), (3.0, 0.0, 0.0, 1.0)))
    assert (m.shells, m.volume, m.closed) == (2, 2.0, True)


def test_cubes_meeting_at_a_corner_are_two_shells() -> None:
    # Shells join through shared edges, not shared vertices.
    m = measure(stl((0.0, 0.0, 0.0, 1.0), (1.0, 1.0, 1.0, 1.0)))
    assert (m.shells, m.volume) == (2, 2.0)


def test_cavity_is_two_shells_and_subtracts() -> None:
    m = measure(stl((0.0, 0.0, 0.0, 10.0), (2.0, 2.0, 2.0, 5.0), flip=True))
    assert (m.shells, m.volume, m.closed) == (2, 875.0, True)


def test_open_mesh_is_not_closed() -> None:
    assert measure(stl((0.0, 0.0, 0.0, 1.0), drop=1)).closed is False


def test_empty_and_malformed() -> None:
    assert measure("solid x\nendsolid x\n") == EMPTY
    for bad in (
        "",
        "facet normal 0 0 0\n",
        "solid x\n vertex 1 2\n",
        "solid x\n vertex 1 2 nan\n endloop\n",
    ):
        with pytest.raises(MeshError):
            measure(bad)


# ---- declarations ----


@pytest.mark.parametrize(
    ("fields", "match"),
    [
        (("measure", "m", 1.0, None, None, None, None, True), "vol_tol"),
        (("measure", "m", None, None, [1.0, 2.0], 0.1, None, True), "size"),
        (("measure", "m", None, None, None, None, 1.5, True), "whole number"),
        (("measure", "m", None, None, None, None, None, False), "nothing to check"),
        (("disjoint", "d", -1.0), "vol_tol"),
        (("overlap", "o", 0.0), "min_volume"),
        (("clearance", "c", 0.0, 0.0), "gap"),
        (("clearance", "c", 1.0, None), "vol_tol"),
        (("bogus", "b"), "unknown"),
        (("render", ""), "malformed"),
    ],
)
def test_validate_rejects(fields: tuple[object, ...], match: str) -> None:
    with pytest.raises(DeclarationError, match=match):
        geometry.validate(fields)


# ---- stages ----


def test_stage_error_is_never_measured() -> None:
    # 2026 builds still export geometry made before an error (F4).
    r = RunResult(
        0, "", "ERROR: Assertion 'false' failed\n", False, exported=stl((0.0, 0.0, 0.0, 1.0))
    )
    with pytest.raises(geometry.StageError, match="reported an error"):
        geometry.judge_stage(r, "a")


def test_stage_empty_and_odd_exits() -> None:
    empty = RunResult(1, "", "Current top level object is empty.\n", False)
    assert geometry.judge_stage(empty, "ab")[0] == EMPTY
    with pytest.raises(geometry.StageError, match="status 1"):
        geometry.judge_stage(RunResult(1, "", "something else\n", False), "a")
    with pytest.raises(geometry.StageError, match="status 139"):
        geometry.judge_stage(RunResult(139, "", "", False), "a")
    with pytest.raises(geometry.StageError) as e:
        geometry.judge_stage(RunResult(None, "", "", True), "a")
    assert e.value.verdict == "timeout"


def test_stage_engine_warnings_are_reported_not_judged() -> None:
    r = RunResult(
        0,
        "",
        "WARNING: Object may not be a valid 2-manifold\n",
        False,
        exported=stl((0.0, 0.0, 0.0, 1.0)),
    )
    measures, warnings = geometry.judge_stage(r, "ab")
    assert (measures.volume, warnings) == (1.0, ["WARNING: Object may not be a valid 2-manifold"])


# ---- evaluation ----

CUBE = measure(stl((0.0, 0.0, 0.0, 10.0)))
OPEN = measure(stl((0.0, 0.0, 0.0, 10.0), drop=1))


def test_evaluate_pairs() -> None:
    stages = {"a": CUBE, "b": CUBE, "ab": EMPTY}
    assert geometry.evaluate(("disjoint", "d", 0.0), stages).passed
    assert not geometry.evaluate(("overlap", "o", 1e-6), stages).passed
    stages["ab"] = CUBE
    assert geometry.evaluate(("overlap", "o", 1000.0), stages).passed
    assert (
        geometry.evaluate(("disjoint", "d", 1e-9), stages).detail == "overlap 1000, allowed 1e-09"
    )


@pytest.mark.parametrize(
    ("a", "b", "match"), [(EMPTY, CUBE, "part A is empty"), (CUBE, OPEN, "part B is not closed")]
)
def test_evaluate_bad_operands(a, b, match: str) -> None:
    with pytest.raises(geometry.StageError, match=match):
        geometry.evaluate(("disjoint", "d", 0.0), {"a": a, "b": b, "ab": EMPTY})


def test_evaluate_measure() -> None:
    ok = geometry.evaluate(
        ("measure", "m", 1000.0, 1e-9, [10.0, 10.0, 10.0], 1e-9, 1.0, True), {"a": CUBE}
    )
    assert ok.passed, ok.detail
    bad = geometry.evaluate(
        ("measure", "m", 999.0, 0.5, [10.0, 10.0, 11.0], 0.1, 2.0, True), {"a": OPEN}
    )
    assert bad.detail == (
        "volume 833.3333333333334, expected 999 ± 0.5; size z 10, expected 11 ± 0.1; "
        "1 shells, expected 2; the part is not closed"
    )
    assert geometry.evaluate(("render", "r"), {"a": EMPTY}).detail == "the part is empty"
