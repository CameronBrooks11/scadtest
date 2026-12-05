"""Unit tests that need no OpenSCAD: protocol, comparison, messages, verdicts."""

from __future__ import annotations

import math

import pytest

from scadtest import compare, protocol
from scadtest.messages import assertion_message, classify
from scadtest.openscad import RunResult, scad_string
from scadtest.report import json_value
from scadtest.runner import judge

N = "abc123"


def rec(kind: str, *fields: str) -> str:
    return f'ECHO: "scadtest/1 {N} {kind}{"".join(" " + f for f in fields)}"'


def run(*lines: str, rc: int | None = 0, stderr: str = "", timed_out: bool = False) -> RunResult:
    return RunResult(rc, "\n".join(lines) + "\n", stderr, timed_out)


END = rec("end")
ENTER = rec("enter", "s:c")
PASS_CHECK = rec("check", "s:eq", "s:x", "n:1p0", "n:1p0", "u", "u")
FAIL_CHECK = rec("check", "s:eq", "s:y", "n:1p0", "n:2p0", "u", "u")


# ---- protocol ----


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("u", None),
        ("t", True),
        ("f", False),
        ("n:0p0", 0.0),
        ("n:3p0", 3.0),
        ("n:-5404319552844596p-54", -(0.1 + 0.2)),
        ("n:1p-1074", 5e-324),
        ("s:", ""),
        ("s:a~20;b~20ac;~1f600;", "a b€😀"),
        ("[]", []),
        ("[n:1p0,[s:x,u],t]", [1.0, ["x", None], True]),
        ("x:function", protocol.Unsupported("function")),
    ],
)
def test_decode_value(text: str, value: object) -> None:
    assert protocol.decode_value(text) == value


def test_decode_special_numbers() -> None:
    assert math.copysign(1, protocol.decode_number("-0")) == -1
    assert math.isnan(protocol.decode_number("nan"))
    assert protocol.decode_number("-inf") == -math.inf


@pytest.mark.parametrize(
    "text",
    [
        "",
        "n:1.5",
        "n:9007199254740992p0",
        "n:1p2000",
        "s:a b",
        "s:~zz;",
        "s:~110000;",
        "[n:1p0",
        "q",
        "tt",
    ],
)
def test_decode_rejects(text: str) -> None:
    with pytest.raises(protocol.ProtocolError):
        protocol.decode_value(text)


def test_parse_record() -> None:
    assert protocol.parse('"hello"', N) is None
    r = protocol.parse(f'"scadtest/1 {N} check s:eq s:x n:1p0 n:1p0 u u"', N)
    assert r == protocol.Record("check", ("eq", "x", 1.0, 1.0, None, None))
    with pytest.raises(protocol.ProtocolError, match="another nonce"):
        protocol.parse('"scadtest/1 zzz end"', N)
    with pytest.raises(protocol.ProtocolError, match="unknown record kind"):
        protocol.parse(f'"scadtest/1 {N} bogus"', N)


# ---- comparison ----


def test_eq_is_type_strict() -> None:
    assert compare.eq(True, 1.0).passed is False
    assert compare.eq(1.0, True).passed is False
    assert compare.eq(None, None).passed is True
    assert compare.eq(None, 3.0).detail == "undef (undef), expected 3 (number)"
    assert compare.eq("1", 1.0).passed is False


def test_eq_numbers() -> None:
    assert compare.eq(-0.0, 0.0).passed
    assert not compare.eq(math.nan, math.nan).passed
    assert compare.eq(math.inf, math.inf).passed
    assert not compare.eq(math.inf, -math.inf).passed


def test_eq_lists() -> None:
    assert compare.eq([1.0, [2.0]], [1.0, [2.0]]).passed
    assert compare.eq([1.0, 2.0], [1.0, 2.0, 3.0]).detail == "length 2, expected 3"
    assert (
        compare.eq([1.0, [2.0, 3.0]], [1.0, [2.0, 4.0]]).detail
        == "at [1][1]: 3, expected 4 (difference -1)"
    )


def test_approx() -> None:
    assert compare.approx(0.1 + 0.2, 0.3, 1e-12, 0.0).passed
    assert not compare.approx(1.0, 1.1, 0.05, 0.0).passed
    assert compare.approx(1000.001, 1000.0, 0.0, 1e-5).passed
    assert not compare.approx(math.nan, math.nan, 1.0, 0.0).passed
    assert compare.approx(math.inf, math.inf, 1.0, 0.0).passed
    assert not compare.approx(math.inf, 1e308, 1e308, 0.0).passed
    assert compare.approx([1.0, "a"], [1.05, "a"], 0.1, 0.0).passed
    assert not compare.approx([1.0, "a"], [1.0, "b"], 0.1, 0.0).passed


@pytest.mark.parametrize(
    ("abs_tol", "rel_tol", "match"),
    [
        (0.0, 0.0, "abs > 0 or rel > 0"),
        (-1.0, 0.0, "abs must be"),
        (math.inf, 0.0, "abs must be"),
        (0.0, math.nan, "rel must be"),
        (None, 0.0, "abs must be"),
        (True, 0.0, "abs must be"),
    ],
)
def test_approx_rejects_bad_tolerance(abs_tol: object, rel_tol: object, match: str) -> None:
    with pytest.raises(compare.DeclarationError, match=match):
        compare.approx(1.0, 1.0, abs_tol, rel_tol)


def test_unsupported_operands() -> None:
    with pytest.raises(compare.DeclarationError, match="function"):
        compare.eq([protocol.Unsupported("function")], [1.0])


def test_is_true() -> None:
    assert compare.is_true(True).passed
    for v in (1.0, [1.0], math.nan, "true", None):
        assert not compare.is_true(v).passed


# ---- messages ----


def test_classify_and_continuation() -> None:
    ms = classify('ECHO: "a\nb"\nWARNING: w\nDEPRECATED: d\nERROR: e\nTRACE: t\n')
    assert [(m.kind, m.text) for m in ms] == [
        ("echo", '"a\nb"'),
        ("warning", "w"),
        ("warning", "d"),
        ("error", "e"),
        ("trace", "t"),
    ]
    assert [m.kind for m in classify("Can't parse file 'x'!\n\n")] == ["other"]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("Assertion '(w > 0)' failed: \"w must be > 0\" in file a.scad, line 2", "w must be > 0"),
        ("Assertion 'x' failed: \"two\nlines\" in file a.scad, line 2", "two\nlines"),
        ("Assertion 'false' failed in file a.scad, line 1", ""),
        ("Assertion 'x' failed: \"m\" on line 3", "m"),
        ("Parser error: syntax error in file a.scad, line 3", None),
    ],
)
def test_assertion_message(text: str, message: str | None) -> None:
    assert assertion_message(text) == message


# ---- verdicts (spec §9) ----


def verdict(result: RunResult, **kw) -> tuple[str, str]:
    kw.setdefault("case", "c")
    r = judge(result, N, file="f.scad", **kw)
    return r.verdict, r.detail


def test_verdict_rows() -> None:
    assert verdict(run(ENTER, PASS_CHECK, END)) == ("pass", "")
    assert verdict(run(timed_out=True, rc=None))[0] == "timeout"
    assert verdict(run(ENTER, PASS_CHECK, END, rc=139)) == (
        "error",
        "openscad exited with status 139",
    )
    assert verdict(run(ENTER, PASS_CHECK, END, stderr="boom"))[1] == "unexpected output on stderr"
    assert verdict(run(ENTER, PASS_CHECK, rec("check", "eq"), END))[1].startswith("protocol error")
    assert verdict(run(ENTER, PASS_CHECK, "ERROR: x", END))[0] == "error"
    assert verdict(run(PASS_CHECK, END))[1] == "case 'c' did not run"
    assert verdict(run(ENTER, PASS_CHECK)) == (
        "incomplete",
        "the run stopped before the end of the file",
    )
    assert verdict(run(ENTER, END)) == ("fail", "no checks ran")
    assert verdict(run(ENTER, PASS_CHECK, "WARNING: w", END))[0] == "fail"
    assert verdict(run(ENTER, PASS_CHECK, "WARNING: w", END), strict_warnings=False)[0] == "pass"
    assert verdict(run(ENTER, PASS_CHECK, FAIL_CHECK, END)) == ("fail", "1 of 2 checks failed")


def test_verdict_expected_failure() -> None:
    err = "ERROR: Assertion '(w > 0)' failed: \"w must be > 0\" in file a.scad, line 2"
    assert verdict(run(ENTER, err), fails="must be") == ("pass", "")
    assert verdict(run(ENTER, err), fails="other")[0] == "fail"
    assert verdict(run(ENTER, END), fails="must be")[0] == "fail"
    assert verdict(run(ENTER, "ERROR: Parser error: x", END), fails="must be")[0] == "fail"
    assert verdict(run(ENTER, FAIL_CHECK, err), fails="must be")[0] == "fail"
    assert verdict(run(ENTER, "WARNING: w", err), fails="must be")[0] == "fail"
    assert (
        verdict(run(ENTER, "WARNING: w", err), fails="must be", strict_warnings=False)[0] == "pass"
    )
    assert verdict(run(ENTER, err, rc=134), fails="must be")[0] == "error"


# ---- encoding helpers ----


def test_scad_string() -> None:
    assert scad_string('a"b\\c\nd\x01') == '"a\\"b\\\\c\\nd\\u0001"'


def test_json_value_is_standard_json() -> None:
    assert json_value(math.nan) == {"exact": "nan", "approx": "nan"}
    assert json_value(-0.0) == {"exact": "-0", "approx": "-0"}
    assert json_value(0.1 + 0.2) == {
        "exact": "1351079888211149p-52",
        "approx": "0.30000000000000004",
    }
    assert json_value([None, True, "s"]) == [None, True, "s"]
