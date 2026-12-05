// scadtest spike: milestone 0. THROWAWAY. Proves the mechanisms in
// docs/spec.md; it is not the v1 library. Protocol scadtest/1 (spec §6).

// ---- runner-provided context (absent when opened directly in the GUI) ----

function st__mode() = is_undef($st_mode) ? "direct" : $st_mode;
function st__nonce() = is_undef($st_nonce) ? "direct" : $st_nonce;
function st__in_case() = is_undef($st_in_case) ? false : $st_in_case;
function st__stage() = is_undef($st_stage) ? "ab" : $st_stage;

// ---- encoding: every function returns a list of code points ----

function st__digits(n) =                 // non-negative integer < 2^53, exact
    n < 10 ? [48 + n] : concat(st__digits((n - n % 10) / 10), [48 + n % 10]);

function st__hex(n) =
    n < 16 ? [n < 10 ? 48 + n : 87 + n] : concat(st__hex((n - n % 16) / 16), st__hex(n % 16));

function st__int(n) = n < 0 ? concat([45], st__digits(-n)) : st__digits(n);

// Largest e with 2^e <= a, for finite a > 0. ln() gives a guess; the loop fixes it.
function st__exp2(a, e) =
    pow(2, e) > a ? st__exp2(a, e - 1) : pow(2, e + 1) <= a ? st__exp2(a, e + 1) : e;

function st__num(x) =
    x != x ? [110, 97, 110]                                   // nan
  : x == 1 / 0 ? [105, 110, 102]                              // inf
  : x == -1 / 0 ? [45, 105, 110, 102]                         // -inf
  : x == 0 ? (1 / x < 0 ? [45, 48] : [48, 112, 48])           // -0 | 0p0
  : let (
        a = abs(x),
        e0 = st__exp2(a, floor(ln(a) / ln(2))),
        e = max(e0 - 52, -1074),                              // subnormals: fixed scale
        m = a / pow(2, e)                                     // exact: integer < 2^53
    )
    concat(x < 0 ? [45] : [], st__digits(m), [112], st__int(e));

function st__safe(c) =
    (c >= 48 && c <= 57) || (c >= 65 && c <= 90) || (c >= 97 && c <= 122) || c == 46 || c == 95 || c == 45;

function st__str(s) = [for (ch = s) let (c = ord(ch)) each (st__safe(c) ? [c] : concat([126], st__hex(c), [59]))];

function st__enc(v) =
    is_undef(v) ? [117]
  : is_bool(v) ? [v ? 116 : 102]
  : is_string(v) ? concat([115, 58], st__str(v))
  : is_list(v) ? concat([91], [for (i = [0:1:len(v) - 1]) each concat(i > 0 ? [44] : [], st__enc(v[i]))], [93])
  : is_function(v) ? concat([120, 58], st__str("function"))
  : (is_num(v) || v != v) ? concat([110, 58], st__num(v))
  : concat([120, 58], st__str("other"));                    // range, object, ...

function st__record(kind, fields) =
    chr(concat([for (c = "scadtest/1") ord(c)], [32], st__str(st__nonce()), [32], [for (c = kind) ord(c)],
               [for (f = fields) each concat([32], st__enc(f))]));

module st__emit(kind, fields) echo(st__record(kind, fields));

// ---- public API (spike subset) ----

module st_case(name, fails = undef, set = undef) {
    if (st__mode() == "list") st__emit("case", [name, fails, set]);
    else if (st__mode() == "direct" || $st_case == name) {
        st__emit("enter", [name]);
        $st_in_case = true;
        children();
    }
}

function st__active() = st__mode() != "run" || st__in_case();

module st_eq(name, actual, expected) if (st__active()) st__emit("check", ["eq", name, actual, expected, undef, undef]);
module st_approx(name, actual, expected, abs = 0, rel = 0)
    if (st__active()) st__emit("check", ["approx", name, actual, expected, abs, rel]);
module st_true(name, value) if (st__active()) st__emit("check", ["true", name, value, true, undef, undef]);

module st_disjoint(name, vol_tol) {
    assert($children == 2, "st_disjoint takes exactly two children");
    if (st__active()) {
        if (st__mode() != "list") st__emit("geom", ["disjoint", name, vol_tol]);
        if (st__stage() == "a") children(0);
        else if (st__stage() == "b") children(1);
        else intersection() { children(0); children(1); }
    }
}
