"""End-to-end self-tests (docs/spec.md §11.1): every verdict and trap, on real binaries.

SCADTEST_BINARIES lists the OpenSCAD binaries to test against, separated by spaces
(default: $OPENSCAD, else openscad). A binary that is not installed is skipped, by name,
unless SCADTEST_REQUIRE_BINARIES is set, as in CI: then it fails.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from scadtest import cli, geometry, openscad, runner

FIXTURES = Path(__file__).parent / "fixtures"
BINARIES = os.environ.get("SCADTEST_BINARIES", os.environ.get("OPENSCAD", "openscad")).split()


def _binary(name: str) -> openscad.Binary:
    if not shutil.which(name):
        if os.environ.get("SCADTEST_REQUIRE_BINARIES"):
            pytest.fail(
                f"OpenSCAD binary {name!r} not installed, and SCADTEST_REQUIRE_BINARIES is set"
            )
        pytest.skip(f"OpenSCAD binary {name!r} not installed")
    return openscad.find_binary(name)


@pytest.fixture(params=BINARIES, scope="module")
def binary(request: pytest.FixtureRequest) -> openscad.Binary:
    return _binary(request.param)


def _run(binary: openscad.Binary, *names: str, timeout: float = 60) -> dict[str, runner.CaseResult]:
    opts = runner.Options(binary=binary, timeout=timeout, jobs=8)
    files = [FIXTURES / n for n in names]
    results = runner.run_all(opts, files, lambda f: f.name)
    return {r.id: r for r in results}


VERDICTS = {
    "passes": ("pass", ""),
    "fails a check": ("fail", "1 of 2 checks failed"),
    "expected failure": ("pass", ""),
    "expected failure, wrong message": ("fail", "does not contain 'something else'"),
    "expected failure that does not happen": ("fail", "none failed"),
    "failed check before the expected failure": ("fail", "checks failed before"),
    "warning before the expected failure": ("fail", "a warning came before"),
    "expected failure on another error": ("fail", "does not contain"),
    "unexpected assert": ("error", "reported an error"),
    "no checks": ("fail", "no checks ran"),
    "warning": ("fail", "warning"),
    "undef from an unknown function": ("fail", "warning"),
    "wrong length": ("fail", "1 of 1 checks failed"),
    "nan is not equal to nan": ("fail", "1 of 1"),
    "nan is not true": ("fail", "1 of 1"),
    "true is not 1": ("fail", "1 of 1"),
    "1 is not true": ("fail", "1 of 1"),
    "approx without a tolerance": ("error", "abs > 0 or rel > 0"),
    "negative tolerance": ("error", "abs must be"),
    "duplicate check name": ("error", "two checks named 'same'"),
    "unsupported operand": ("error", "function"),
    "nested case": ("error", "cannot be nested"),
    "forged record": ("error", "another nonce"),
    "exact values in the report": ("pass", ""),
    "text with separators": ("pass", ""),
}


def test_every_verdict(binary: openscad.Binary) -> None:
    results = _run(binary, "verdicts.scad")
    assert len(results) == len(VERDICTS), sorted(results)
    for case, (verdict, detail) in VERDICTS.items():
        r = results[f"verdicts.scad::{case}"]
        assert (r.verdict, detail in r.detail) == (verdict, True), (case, r.verdict, r.detail)


def test_failure_details(binary: openscad.Binary) -> None:
    results = _run(binary, "verdicts.scad")
    bad = results["verdicts.scad::fails a check"].checks
    assert [(c.name, c.passed) for c in bad] == [("good", True), ("bad", False)]
    assert bad[1].detail == "0.30000000000000004, expected 0.3 (difference 5.551115123125783e-17)"
    trap = results["verdicts.scad::undef from an unknown function"].checks
    assert trap[0].detail == "undef (undef), expected 3 (number)"
    short = results["verdicts.scad::wrong length"].checks
    assert short[0].detail == "length 2, expected 3"


def test_implicit_case(binary: openscad.Binary) -> None:
    results = _run(binary, "implicit_pass.scad", "implicit_empty.scad")
    assert len(results) == 2
    ok = results["implicit_pass.scad"]
    assert (ok.verdict, len(ok.checks)) == ("pass", 6), ok.detail
    empty = results["implicit_empty.scad"]
    assert (empty.verdict, empty.detail, empty.output) == (
        "fail",
        "no checks ran",
        ['"nothing checked"'],
    )


def test_file_level_errors(binary: openscad.Binary) -> None:
    results = _run(binary, "parse_error.scad", "duplicate_cases.scad", "check_outside_case.scad")
    assert {k: v.verdict for k, v in results.items()} == {
        "parse_error.scad": "error",
        "duplicate_cases.scad": "error",
        "check_outside_case.scad": "error",
    }
    assert "two cases named 'twice'" in results["duplicate_cases.scad"].detail
    assert "checks outside st_case" in results["check_outside_case.scad"].detail


def test_timeout_kills(binary: openscad.Binary) -> None:
    results = _run(binary, "slow.scad", timeout=2)
    assert [(k, r.verdict) for k, r in results.items()] == [("slow.scad::slow", "timeout")]


def test_cli_exit_codes(
    binary: openscad.Binary, tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    f = str(FIXTURES / "verdicts.scad")
    base = ["--openscad", binary.path]
    assert cli.main([*base, f, "-k", "::passes"]) == 0
    assert cli.main([*base, f, "-k", "fails a check"]) == 1
    assert cli.main([*base, f, "-k", "unexpected assert"]) == 2
    assert cli.main([*base, f, "-k", "no such case"]) == 5
    assert cli.main([*base, str(tmp_path)]) == 5  # no test files
    assert cli.main([*base, f, "--timeout", "0"]) == 64
    assert cli.main([*base, f, "--warnings", "allow", "-k", "::warning"]) == 0
    report = tmp_path / "r.json"
    assert cli.main([*base, f, "-k", "exact values", "--report", str(report)]) == 0
    doc = json.loads(report.read_text())
    check = doc["cases"][0]["checks"][0]
    assert check["actual"] == {"exact": "1351079888211149p-52", "approx": "0.30000000000000004"}
    assert doc["summary"]["pass"] == 1
    capsys.readouterr()


GEOMETRY = {
    "renders": ("pass", ""),
    "renders nothing": ("fail", "1 of 1"),
    "measures a cube": ("pass", ""),
    "wrong size": ("fail", "1 of 1"),
    "volume without a tolerance": ("error", "vol_tol must be"),
    "measures nothing": ("error", "nothing to check"),
    "a sealed cavity is two shells": ("pass", ""),
    "two separate cubes are two shells": ("pass", ""),
    "disjoint, apart": ("pass", ""),
    "disjoint, touching": ("pass", ""),
    "disjoint, overlapping": ("fail", "1 of 1"),
    "overlap, touching": ("fail", "1 of 1"),
    "overlap, overlapping": ("pass", ""),
    "overlap needs a positive volume": ("error", "min_volume must be"),
    "empty part": ("error", "part B is empty"),
    "clearance met": ("pass", ""),
    "clearance not met": ("fail", "1 of 1"),
    "disjoint needs two parts": ("error", "takes exactly two parts"),
    "two geometry checks": ("error", "one geometry check"),
    "values and geometry": ("pass", ""),
    "assert after geometry": ("error", "reported an error"),
}
# Errors found when the case is evaluated, before any geometry is exported: they stand on a
# binary that cannot measure. Every other outcome there is "unsupported".
FOUND_BEFORE_MEASURING = {
    "volume without a tolerance",
    "measures nothing",
    "overlap needs a positive volume",
    "disjoint needs two parts",
    "two geometry checks",
    "assert after geometry",
}
GEOMETRY_DETAILS = {
    "wrong size": "size z 10, expected 11 ± 0.01",
    "disjoint, overlapping": "overlap 50, allowed 1e-09",
    "overlap, touching": "overlap 0, needed 1e-06",
    "clearance not met": "overlap 100 with B grown by 2, allowed 1e-09",
}


def _backends(binary: openscad.Binary) -> list[str | None]:
    return [None] if binary.version.endswith("2021.01") else [None, "CGAL"]


def _run_geometry(binary: openscad.Binary, backend: str | None, *names: str):
    opts = runner.Options(binary=binary, backend=backend, timeout=120, jobs=8)
    results = runner.run_all(opts, [FIXTURES / n for n in names], lambda f: f.name)
    return {r.id: r for r in results}


def test_geometry_verdicts(binary: openscad.Binary) -> None:
    for backend in _backends(binary):
        supported = geometry.probe(binary, backend) is None
        results = _run_geometry(binary, backend, "geometry.scad")
        assert len(results) == len(GEOMETRY), sorted(results)
        for case, (verdict, detail) in GEOMETRY.items():
            r = results[f"geometry.scad::{case}"]
            if not supported and case not in FOUND_BEFORE_MEASURING:
                verdict, detail = "unsupported", "exact STL"
            assert (r.verdict, detail in r.detail) == (verdict, True), (
                backend,
                case,
                r.verdict,
                r.detail,
            )
            if supported and case in GEOMETRY_DETAILS:
                assert [c.detail for c in r.checks if not c.passed] == [GEOMETRY_DETAILS[case]], (
                    case
                )


def test_geometry_probe_matches_version(binary: openscad.Binary) -> None:
    for backend in _backends(binary):
        reason = geometry.probe(binary, backend)
        assert (reason is None) == (not binary.version.endswith("2021.01")), (backend, reason)


def test_stray_geometry(binary: openscad.Binary) -> None:
    results = _run_geometry(binary, None, "stray_geometry.scad", "geometry_outside_case.scad")
    loose = results["geometry_outside_case.scad"]
    assert (loose.verdict, "must be inside st_case" in loose.detail) == ("error", True)
    if geometry.probe(binary, None) is not None:
        assert results["stray_geometry.scad::renders"].verdict == "unsupported"
        assert len(results) == 2
        return
    assert len(results) == 3
    assert results["stray_geometry.scad::renders"].verdict == "error"
    assert "geometry outside st_case (12 triangles)" in results["stray_geometry.scad"].detail


SET = {
    "defaults": ("pass", ""),
    "overrides": ("pass", ""),
    "through includes": ("pass", ""),
    "exact values": ("pass", ""),
    "empty set": ("pass", ""),
    "unknown name": ("error", "'widht' is not assigned at the top level"),
    "name only a used library assigns": ("error", "'libvar' is not assigned at the top level"),
    "used library, also assigned here": ("pass", ""),
    "reserved name": ("error", "$st_ names are scadtest's"),
    "function value": ("error", "type function cannot be passed"),
    "not pairs": ("error", "is not a [name, value] pair"),
    "name twice": ("error", "set names 'width' twice"),
    "set removes its own case": ("error", "did not run"),
}


def test_set(binary: openscad.Binary) -> None:
    results = _run(binary, "set.scad")
    assert len(results) == len(SET), sorted(results)
    for case, (verdict, detail) in SET.items():
        r = results[f"set.scad::{case}"]
        assert (r.verdict, detail in r.detail) == (verdict, True), (case, r.verdict, r.detail)
    assert len(results["set.scad::exact values"].checks) == 6


def test_set_geometry(binary: openscad.Binary) -> None:
    results = _run_geometry(binary, None, "set_geometry.scad")
    if geometry.probe(binary, None) is not None:
        assert {r.verdict for r in results.values()} == {"unsupported"}
        assert len(results) == 3
        return
    assert {k: r.verdict for k, r in results.items()} == {
        "set_geometry.scad::sized by set": "pass",
        "set_geometry.scad::stray only with set": "error",
        "set_geometry.scad::plain": "pass",
        "set_geometry.scad": "error",
    }
    stray = results["set_geometry.scad"].detail
    assert "with the set of case 'stray only with set' (12 triangles)" in stray
