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

from scadtest import cli, openscad, runner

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
    "set is not supported yet": ("error", "set is not supported"),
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
