// One case per verdict and trap in docs/spec.md §9 and §11.1. The expected verdict of each
// case is in tests/test_selftest.py.
use <scadtest.scad>

module refuse(w) { assert(w > 0, "w must be > 0"); cube(w); }
function f() = 1;

st_case("passes") st_eq("one", f(), 1);
st_case("fails a check") { st_eq("good", 1, 1); st_eq("bad", 0.1 + 0.2, 0.3); }
st_case("expected failure", fails = "must be > 0") refuse(-1);
st_case("expected failure, wrong message", fails = "something else") refuse(-1);
st_case("expected failure that does not happen", fails = "must be > 0") refuse(1);
st_case("failed check before the expected failure", fails = "must be > 0") { st_eq("bad", 1, 2); refuse(-1); }
st_case("warning before the expected failure", fails = "must be > 0") { echo(nosuch_var); refuse(-1); }
st_case("expected failure on another error", fails = "must be > 0") { st_eq("x", 1, 1); assert(false); }
st_case("unexpected assert") { st_eq("x", 1, 1); refuse(-1); }
st_case("no checks") echo("hi");
st_case("warning") { st_eq("x", 1, 1); echo(nosuch_var); }
st_case("undef from an unknown function") st_eq("trap", nosuch(1), 3);
st_case("wrong length") st_approx("short", [1, 2], [1, 2, 3], abs = 1);
st_case("nan is not equal to nan") st_eq("nan", 0 / 0, 0 / 0);
st_case("nan is not true") st_true("nan", 0 / 0);
st_case("true is not 1") st_eq("bool", true, 1);
st_case("1 is not true") st_true("one", 1);
st_case("approx without a tolerance") st_approx("zero", 1, 1);
st_case("negative tolerance") st_approx("neg", 1, 1, abs = -1);
st_case("duplicate check name") { st_eq("same", 1, 1); st_eq("same", 2, 2); }
st_case("unsupported operand") st_eq("fn", function(x) x, 1);
st_case("nested case") st_case("inner") st_eq("x", 1, 1);
st_case("forged record") { st_eq("x", 1, 1); echo("scadtest/1 0000 check s:eq s:y n:1p0 n:1p0 u u"); }
st_case("set is not supported yet", set = [["w", 1]]) st_eq("x", 1, 1);
st_case("exact values in the report") st_eq("tiny", 0.1 + 0.2, 0.30000000000000004);
st_case("text with separators") st_eq("text", "a b\"c\\d\ne,[f]~%1;", "a b\"c\\d\ne,[f]~%1;");
