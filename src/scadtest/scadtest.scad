// scadtest.scad: the OpenSCAD half of scadtest. https://github.com/CameronBrooks11/scadtest
// MIT License.
//
// Load it with `use <scadtest.scad>`. The modules below report what they are given as
// records on the echo stream (protocol scadtest/1, docs/spec.md §6); the scadtest
// runner decides every verdict. Nothing here asserts.
//
// Public names start with st_, private ones with st__, runner variables with $st_.

// ---- Context set by the runner with -D. Absent when the file is opened directly. ----

function st__mode() = is_undef($st_mode) ? "direct" : $st_mode;
function st__nonce() = is_undef($st_nonce) ? "direct" : $st_nonce;
function st__selected() = is_undef($st_case) ? undef : $st_case;
function st__in_case() = is_undef($st_in_case) ? false : $st_in_case;

// ---- Encoding. Every function returns a list of Unicode code points. ----

// Decimal digits of an integer 0 <= n < 2^53. `%` is exact on such integers, and so is the
// division once the remainder is removed.
function st__digits(n) =
    n < 10 ? [48 + n] : concat(st__digits((n - n % 10) / 10), [48 + n % 10]);

function st__hex(n) =
    n < 16 ? [n < 10 ? 48 + n : 87 + n] : concat(st__hex((n - n % 16) / 16), st__hex(n % 16));

function st__int(n) = n < 0 ? concat([45], st__digits(-n)) : st__digits(n);

// The largest e with 2^e <= a, for finite a > 0. ln() gives a guess; the steps correct it.
function st__exp2(a, e) =
    pow(2, e) > a ? st__exp2(a, e - 1) : pow(2, e + 1) <= a ? st__exp2(a, e + 1) : e;

// A number as <mantissa>p<exponent>, exact: mantissa * 2^exponent == x.
function st__num(x) =
    x != x ? [110, 97, 110]
  : x == 1 / 0 ? [105, 110, 102]
  : x == -1 / 0 ? [45, 105, 110, 102]
  : x == 0 ? (1 / x < 0 ? [45, 48] : [48, 112, 48])
  : let (
        a = abs(x),
        e = max(st__exp2(a, floor(ln(a) / ln(2))) - 52, -1074),
        m = a / pow(2, e)
    )
    concat(x < 0 ? [45] : [], st__digits(m), [112], st__int(e));

function st__safe(c) =
    (c >= 48 && c <= 57) || (c >= 65 && c <= 90) || (c >= 97 && c <= 122) || c == 46 || c == 95 || c == 45;

// Every code point outside [A-Za-z0-9._-] becomes ~<hex>; so that no quote, backslash, newline,
// separator or % reaches the output. 2021.01 aborts on an echoed % followed by a digit.
function st__str(s) =
    [for (ch = s) let (c = ord(ch)) each (st__safe(c) ? [c] : concat([126], st__hex(c), [59]))];

function st__value(v) =
    is_undef(v) ? [117]
  : is_bool(v) ? [v ? 116 : 102]
  : is_string(v) ? concat([115, 58], st__str(v))
  : is_list(v) ? concat([91], [for (i = [0:1:len(v) - 1]) each concat(i > 0 ? [44] : [], st__value(v[i]))], [93])
  : is_function(v) ? concat([120, 58], st__str("function"))
  : (is_num(v) || v != v) ? concat([110, 58], st__num(v))
  : concat([120, 58], st__str("other"));

module st__emit(kind, fields) {
    echo(chr(concat(
        [for (c = "scadtest/1") ord(c)], [32], st__str(st__nonce()), [32], [for (c = kind) ord(c)],
        [for (f = fields) each concat([32], st__value(f))]
    )));
}

// ---- Cases ----

// A group of checks the runner runs as one process of its own. fails: the case passes only if
// it stops on a failed assert whose message contains this text. set: [[name, value], ...]
// top-level variables to override for this case.
module st_case(name, fails = undef, set = undef) {
    if (st__in_case()) st__emit("decl", ["st_case cannot be nested", name]);
    else if (st__mode() == "list") st__emit("case", [name, fails, set]);
    else if (st__mode() == "direct" || st__selected() == name) {
        st__emit("enter", [name]);
        $st_in_case = true;
        children();
    }
}

// A check runs when it is in the selected case, or outside any case while the runner lists the
// file (a file without cases is one implicit case), or always when the file is opened directly.
function st__active() = st__mode() != "run" || st__in_case();

// ---- Value checks ----

// actual equals expected under OpenSCAD's equality: same type and shape, numbers exactly.
module st_eq(name, actual, expected) {
    if (st__active()) st__emit("check", ["eq", name, actual, expected, undef, undef]);
}

// Same shape and types; each number within max(abs, rel * |expected|). Name the tolerance.
module st_approx(name, actual, expected, abs = 0, rel = 0) {
    if (st__active()) st__emit("check", ["approx", name, actual, expected, abs, rel]);
}

// value is the boolean true. 1, a non-empty list and nan are not.
module st_true(name, value) {
    if (st__active()) st__emit("check", ["true", name, value, true, undef, undef]);
}

// ---- Geometry checks ----
//
// Each geometry check sits alone in a case. The runner exports the case to ASCII STL in
// stages selected by $st_stage and measures them: "a" and "b" are the two parts on their own,
// "ab" is what the check measures. Opened directly, a check shows its parts unchanged.

function st__stage() = is_undef($st_stage) ? "all" : $st_stage;

// Declares a geometry check and draws its children, or, outside a case, reports a declaration
// error in the list pass and draws nothing. ok says whether the check got the parts it needs.
module st__geometry(name, fields, ok, need) {
    if (st__mode() == "list") {
        if (!st__in_case()) st__emit("decl", ["a geometry check must be inside st_case", name]);
    } else if (st__mode() == "direct" || st__in_case()) {
        if (!ok) st__emit("decl", [str(fields[0], " takes ", need), name]);
        else {
            st__emit("geom", concat([fields[0], name], [for (i = [1:1:len(fields) - 1]) fields[i]]));
            children();
        }
    }
}

// The part renders, is not empty, and is closed.
module st_render(name) {
    st__geometry(name, ["render"], $children > 0, "a part") children();
}

// The part's measured properties match. volume needs vol_tol and size ([dx, dy, dz] of the
// bounding box) needs len_tol; shells counts closed surfaces; closed requires a closed surface.
module st_measure(name, volume = undef, vol_tol = undef, size = undef, len_tol = undef, shells = undef, closed = true) {
    st__geometry(name, ["measure", volume, vol_tol, size, len_tol, shells, closed], $children > 0, "a part") children();
}

// Draws stage "a" (first child), "b" (second child) or "ab" (their intersection, or for a
// clearance the first child against the second grown by a cube of half-width gap).
module st__pair(gap = 0) {
    stage = st__stage();
    if (stage == "a") children(0);
    else if (stage == "b") children(1);
    else if (stage == "ab" && gap > 0) intersection() {
        children(0);
        minkowski() { children(1); cube(2 * gap, center = true); }
    }
    else if (stage == "ab") intersection() { children(0); children(1); }
    else { children(0); children(1); }
}

// The two parts overlap by at most vol_tol. Parts that only touch pass.
module st_disjoint(name, vol_tol) {
    st__geometry(name, ["disjoint", vol_tol], $children == 2, "exactly two parts") st__pair() { children(0); children(1); }
}

// The two parts overlap by at least min_volume (> 0).
module st_overlap(name, min_volume) {
    st__geometry(name, ["overlap", min_volume], $children == 2, "exactly two parts") st__pair() { children(0); children(1); }
}

// The first part and the second grown by a cube of half-width gap overlap by at most vol_tol.
// With vol_tol = 0 on exact geometry the parts are at least gap apart. Slower than st_disjoint.
module st_clearance(name, gap, vol_tol) {
    st__geometry(name, ["clearance", gap, vol_tol], $children == 2, "exactly two parts") st__pair(is_num(gap) && gap > 0 ? gap : 0) {
        children(0);
        children(1);
    }
}
