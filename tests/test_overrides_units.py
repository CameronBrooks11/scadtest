"""Unit tests for set= encoding and validation; no OpenSCAD needed."""

from __future__ import annotations

import pytest

from scadtest.compare import DeclarationError
from scadtest.overrides import assigned_names, defines, literal
from scadtest.protocol import Unsupported

# An .ast export as 2021.01, the 2026.10.03 nightly and 2026.11-RC1 all write it.
AST = """function f(x) = let(y = 2) (x + y);
module m() {
\tinner = 3;
\tcube(inner);
}
deep = 7;
//Parameter("")
width = 1;
$fn = 12;
s = "a\\nfake = 1;\\"q";
if((width > 0)) {
\tcond = 5;
}
echo(width = width);
"""


def test_assigned_names_reads_only_the_top_level() -> None:
    assert assigned_names(AST) == {"deep", "width", "$fn", "s"}


@pytest.mark.parametrize(
    ("value", "source"),
    [
        (None, "undef"),
        (True, "true"),
        (False, "false"),
        (0.1, "0.1"),
        (-0.0, "-0.0"),
        (5e-324, "5e-324"),
        (float("inf"), "1/0"),
        (float("-inf"), "-1/0"),
        (float("nan"), "0/0"),
        ('a"b\\c\n€', '"a\\"b\\\\c\\n€"'),
        ([1.0, [None, "x"], []], '[1.0, [undef, "x"], []]'),
    ],
)
def test_literal(value: object, source: str) -> None:
    assert literal(value) == source


def test_literal_refuses_unsupported() -> None:
    with pytest.raises(DeclarationError, match="type range"):
        literal([1.0, Unsupported("range")])


def test_defines_keeps_order() -> None:
    assert defines([["width", 3.0], ["s", "x"]], frozenset({"width", "s"})) == (
        ("width", "3.0"),
        ("s", '"x"'),
    )


@pytest.mark.parametrize(
    ("set_", "match"),
    [
        ("width", "must be a list"),
        ([["width"]], "not a \\[name, value\\] pair"),
        ([[1.0, 2.0]], "not a \\[name, value\\] pair"),
        ([["$st_mode", "run"]], "scadtest's"),
        ([["width", 1.0], ["width", 2.0]], "twice"),
        ([["widht", 1.0]], "'widht' is not assigned"),
        ([["width = 1; echo(1); x", 1.0]], "is not assigned"),
    ],
)
def test_defines_refuses(set_: object, match: str) -> None:
    with pytest.raises(DeclarationError, match=match):
        defines(set_, frozenset({"width"}))
