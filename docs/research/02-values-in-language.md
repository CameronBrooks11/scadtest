# 02 — What can be tested inside the OpenSCAD language

Binaries: `openscad-stable` = 2021.01, `openscad` = 2026.10.03 nightly. Source
refs: `openscad-2021.01` (tag), `openscad-2026.11-RC1`, `master` (`da3cfdd2`).
Paths below are `ref:file:line`. Every experiment ran on both binaries; output
is quoted once when the two agree byte for byte and split where they differ.
Fixtures were run with `<bin> -o <f>.echo <f>.scad` (stderr captured
separately; it was empty in every run below, because `ERROR:`, `WARNING:`
and `TRACE:` lines go into the echo file alongside `ECHO:` lines). Exit
codes and streams belong to area 1. This file treats them only where they
affect in-language design.

No code from other libraries was read for this file. The in-language exact
number formatter in §2.5 is my own prototype.

## Summary: what a test library can and cannot do in-language

1. **A failing `assert` cannot be caught.** It throws `AssertionFailedException`. Nothing in the language catches it. The language has no `try` keyword (`master:src/core/lexer.l:279-291`). The exception unwinds to the file root, which swallows it and stops all evaluation (`master:src/core/SourceFile.cc:189-198`, `openscad-2021.01:src/FileModule.cc:193-200`). So the first failing `assert` ends the whole run, including the test file. A test that expects the code under test to assert needs its own process.
2. **To report many checks in one run, avoid `assert`.** Compute booleans and `echo` them. Many faults are not exceptions at all: an unknown function, variable or module, a wrong argument count, a type error, `sqrt("x")`. Each emits a `WARNING` and yields `undef`, and the run continues. This is good for collecting results, but such a fault can make a check silently compare `undef` with `undef`, which is `true`.
3. **`echo` and `str()` print numbers with only 6 significant digits** (`DC_PRECISION_REQUESTED 6`, `master:src/core/Value.cc:76`, `openscad-2021.01:src/value.cc:65`). Examples: `0.1+0.2` prints `0.3`, `version_num()` prints `2.0261e+7`, and `-0` prints `0`. No built-in prints more digits. Printed numbers therefore cannot serve as golden values. Either compare inside the language and print only the verdict, or format exactly in the language: a 6-line pure function that decomposes the double into an integer mantissa and a binary exponent works on both binaries (§2.5).
4. **Strings are printed raw**, wrapped in `"` with no escaping (`master:src/core/Value.cc:432`, `:506-512`). An embedded `"`, `\` or newline makes echo output ambiguous and lets a value forge a line. The fix works on both binaries: escape in-language with `chr([for (c = s) each …ord(c)…])` (§6).
5. **Comparisons are exact `double` equality.** `==` is structural on lists, so a length mismatch gives `false`, and values of different types compare `false`. `undef == undef` is `true`; `nan == nan` is `false`, and so is `[nan] == [nan]`. `nan` is truthy, so `assert(0/0)` passes. `is_num(0/0)` is `false`. Vector `-` and `+` silently truncate to the shorter operand (`[1,2,3]-[1,2]` gives `[0,0]` with no warning), so `norm(a-b) < eps` passes on vectors of different lengths. An approximate comparison has to check lengths and types itself.
6. **Silent caps can turn loops into no-ops.**
   - A range of 1,000,000 elements or more in a list comprehension yields `[]` with only a `WARNING`. This holds on both binaries.
   - In 2021.01, a module-level `for` over 10,000 elements or more runs zero times with only a `WARNING`. The nightly raises that cap to 1,000,000.
   - Tail recursion is capped at about 1e6 calls. The nightly fails `tail(1000000)` where 2021.01 passes.
   - Non-tail recursion depth depends on the stack. At `ulimit -s 8192`, `nt(5000)` succeeds and `nt(8000)` fails, on both binaries.
7. **Modules return no values.** A test observes a module call only through `echo` or `assert` inside the module, through `$children`, `parent_module()` and `$parent_modules`, and through `$` variables, which are dynamically scoped and so visible to called code, including code loaded with `use`. Nothing in the language captures geometry or another module's echo.
8. **`use` and `include` have hazards.**
   - Under `use`, the library's top-level statements do not run, but its top-level assignments are re-evaluated on every call into the library. A side-effecting assignment echoes once per call.
   - Under `use`, the caller's plain variables are invisible to the library. The caller's `$` variables are visible.
   - When two used libraries define the same name, the later `use` wins, and a local definition beats both.
   - `-D name=val` is appended to every parsed file, the libraries under test included (`master:src/core/SourceFileCache.cc:108`). It overrides library variables of the same name.
9. **`$preview` is `true` under echo, CSG, AST, PNG and similar exports, and `false` under STL and `--render`.** A test run through echo export therefore sees the preview branch of user code (`master:src/openscad.cc:685-689`, `master:src/io/export.cc:167-171`).
10. **Some features need gating.**
    - Function literals, `is_function`, `ord`, `chr`, `let`, `each` and C-style `for` all exist in 2021.01.
    - `object()`, `has_key()` and `is_object()` need `--enable object-function` on the 2026.10.03 nightly. Without it they warn and return `undef`, so `object(a=1) == object(a=2)` is `true`. They were promoted to stable on 2026-11-11 (`e0a27ff8`, #7097) and are ungated in 2026.11-RC1.
    - `version()` returns `[2021, 1, 0]` and `[2026, 10, 3]`. `version_num()` is exact, but it prints lossily.

---

## 1. `assert()`

### 1.1 Forms

| Form | Where | Fixture |
| --- | --- | --- |
| Statement `assert(c, m);` | Top level, module body | a1, a3, a6 |
| Statement with child `assert(c) echo("passes");` | Module scope | tb |
| Expression `assert(c, m) expr` | Function body, `let`, list comprehension | a2, a4 |
| Named arguments `assert(condition = false, message = "named")` | Both | tb |

Implementations: `openscad-2021.01:src/expr.cc:835-855`; `master:src/core/Expression.cc:665-698` (`Assert::performAssert`, `evaluate`).

### 1.2 What a failure prints

```
# a1.scad: x = 3; assert(x > 5, str("x too small: ", x));   (both binaries)
ECHO: "before"
ERROR: Assertion '(x > 5)' failed: "x too small: 3" in file a1.scad, line 4
TRACE: called by 'assert' in file a1.scad, line 4
```

- **Expression text.** The condition is printed re-serialized from the AST, not as source text: it is fully parenthesized, and its number literals use the same 6-digit formatting. With `x = 0.3`, both binaries print `Assertion '(x == 0.3)' failed: "0.3"` for `assert(x == 0.30000000000000004, str(x))`. The printed condition then misrepresents the check that failed.
- **Message.** The message is formatted with `toEchoString()` (`master:src/core/Expression.cc:680-681`, `openscad-2021.01:src/expr.cc:850`). Strings are quoted and unescaped. Any type is accepted, for example `assert(false, [1/3, "q\"x"])` gives `failed: [0.333333, "q"x"]`. Without a message, the line has no `: ...` suffix.
- **No values are printed** other than whatever the message carries.
- **`TRACE` lines differ by version.** The nightly adds `TRACE: call of 'm(v = "s")'`, which carries the module arguments (`master:src/core/UserModule.cc:86-88`), and `TRACE: assignment to "l"` for failures inside top-level assignments (`master:src/core/ScopeContext.cc:27-30`). 2021.01 prints neither.
- **Truthiness** (`v ? 1 : 0` over `[undef, 0, 1, "", "a", [], [0], 0/0, [1:0]]`) gives `[0, 0, 1, 0, 1, 0, 1, 1, 1]` on both binaries. So `nan` is true, `[0]` is true, and the empty range `[1:0]` is true.

### 1.3 Scope of an abort

Every `EvaluationException` (assert, recursion, loop-count) is rethrown at each call frame after its trace line has been logged (`master:src/core/Expression.cc:632-636`, `ModuleInstantiation.cc:84-88`, `UserModule.cc:113-119`). It is caught only at the file root, which discards it and stops: `master:src/core/SourceFile.cc:189-198`, `openscad-2021.01:src/FileModule.cc:193-200`.

- a6: `if (true) { echo("child scope"); assert(false); echo("child after"); } echo("top2");` prints `"child scope"` and the `ERROR`, but neither `"child after"` nor `"top2"`. This is the same on both binaries.
- **Top-level assignments are evaluated before any top-level statement.** In h1, `echo("statement 1"); a = echo("assignment a") 1; echo("statement 2"); b = assert(false, ...) 2;` prints only `ECHO: "assignment a"` and the `ERROR`, with no `"statement 1"`. One failing assignment therefore loses every result in the file.
- Exit status was `0` in all of these echo-export runs. That belongs to area 1; the in-language consequence is that a runner must read the `ERROR:` line.

### 1.4 Recovery

- No language construct recovers. The lexer has no `try` or `catch` keyword at any ref (`master:src/core/lexer.l:279-291`). `master` adds no such builtin: the builtin list is at `master:src/core/builtin_functions.cc:1165-1396`.
- The only way to check without aborting is to evaluate the condition yourself. The code under test must not assert: if a function under test asserts on bad input, the "expect failure" case needs a separate process, and so does every case that follows it.

## 2. Value printing

### 2.1 Observed (p1.scad; identical on both binaries)

```
echo(1, 1.0, -0, 0.1+0.2, 1e-7, 1e-6, 1e-5, 123456, 1234567, 12345678, 1e15, 1e16, 1e20, 1e21, 1e100, 1/3, 2/3, 100/3, 3.14159265358979, 1e-300, 5e-324)
ECHO: 1, 1, 0, 0.3, 1e-7, 1e-6, 0.00001, 123456, 1.23457e+6, 1.23457e+7, 1e+15, 1e+16, 1e+20, 1e+21, 1e+100, 0.333333, 0.666667, 33.3333, 3.14159, 1e-300, 4.94066e-324
echo(0/0, 1/0, -1/0, -(0/0), undef, true, false)  → ECHO: nan, inf, -inf, nan, undef, true, false
echo("abc", "a\"b", "a\\b", "line1\nline2", "tab\there", "é", "☺")
ECHO: "abc", "a"b", "a\b", "line1
line2", "tab	here", "é", "☺"
echo([1,2,[3,[4,"x"]]], [], [undef], [1:3], [1:0.5:3], [0:-1:-3])
ECHO: [1, 2, [3, [4, "x"]]], [], [undef], [1 : 1 : 3], [1 : 0.5 : 3], [0 : -1 : -3]
echo(str(1/3), str(0.1+0.2), str(1e-7), str(-0), str(1e21), str(0/0), str(1/0), str(-1/0))
ECHO: "0.333333", "0.3", "1e-7", "0", "1e+21", "nan", "inf", "-inf"
echo(str("a\"b"), str([1,"a",undef]), str([1:3]), str(true), str(undef))
ECHO: "a"b", "[1, "a", undef]", "[1 : 1 : 3]", "true", "undef"
f = function(x) x+1; echo(f); echo(str(f));
ECHO: function(x) (x + 1)
ECHO: "function(x) (x + 1)"
echo(named=1, "pos", n2=[1,2])  → ECHO: named = 1, "pos", n2 = [1, 2]
echo(-0.0 == 0, str(-0.0), 1/(-0.0))  → ECHO: true, "0", -inf
echo(1.0000001, 1.00000001, 123456.7, 1234567.8, 0.000123456789) → ECHO: 1, 1, 123457, 1.23457e+6, 0.000123457
echo(chr(0), len(chr(0)), "a\x01b")  → ECHO: "", 0, "a<0x01>b"   (control byte emitted raw)
```

Objects, nightly with `--enable object-function` (o1.scad):

```
ECHO: { a = 1; b = "x
y"; c = [1, 2]; d = undef; }
```

### 2.2 Source

- **Number conversion.** Numbers go through the double-conversion `ToPrecision` with 6 digits; trailing zeros are trimmed, and the flags are `UNIQUE_ZERO` (so `-0` prints as `0`) and `EMIT_POSITIVE_EXPONENT_SIGN`. Decimal notation is used for exponents in [-6, 21), with up to 5 leading zeros.
  - 2021.01: `openscad-2021.01:src/value.cc:53-65` (defines), `:157` (`ToPrecision`).
  - master: `master:src/core/Value.cc:62-76` (defines), `:166-179` (`DoubleConvert`).
  - RC1 is identical; only `Value.cc:737` differs from master.
  - In practice, values from 1e-6 up to about 1e6 print in decimal and others go to exponent form, because 6-digit precision forces it, as in `1234567 → 1.23457e+6`.
- **Strings.** At the top level `toEchoString()` adds quotes and nothing else. Inside vectors they are wrapped in `"` with no escaping.
  - `toEchoString()`: `master:src/core/Value.cc:506-512` and `openscad-2021.01:src/value.cc:436-443`.
  - Inside vectors: `master:src/core/Value.cc:432` and `openscad-2021.01:src/value.cc:401-403`.
  - `str()` uses `toString()`, which gives an unquoted top-level string but quoted strings inside vectors.
- **Ranges** print as `[b : s : e]` through the same 6-digit converter (`master:src/core/Value.cc:1413-1421`).
- **2021.01 versus nightly:** I found no formatting difference for any value tested.

### 2.3 Round-trip and ambiguity

- **Numbers do not round-trip.** `0.1+0.2` and `0.3` print identically. `version_num()` prints `2.0261e+7` (nightly) and `2.02101e+7` (stable), and `fact(10)` prints `3.6288e+6`.
- **Strings are ambiguous.** `echo(msg = "a\", b = \"c")` prints `ECHO: msg = "a", b = "c"`, the same as `echo(msg = "a", b = "c")`. Likewise `["a, b", "c"]` cannot be split on `, `.
- **Types collide in printed form.** `-0` and `0` print the same. The number `1` and the string `"1"` differ only by quotes at the top level, and `str(1) == str("1")`.

### 2.4 Literals parse exactly

`boost::lexical_cast<double>` is used at `openscad-2021.01:src/lexer.l:252` and `master:src/core/lexer.l:252`. In lit.scad, `0.30000000000000004 == 0.1+0.2` is `true` and `3.141592653589793 == PI` is `true` on both binaries, so golden values written as 17-significant-digit literals in test source are exact. An out-of-range literal such as `x = 1e400;` is a parser error (exit 1, "Can't parse file"), so `inf` has to be written `1/0`.

### 2.5 Exact formatting in-language (prototype; fp.scad)

```openscad
function _norm(x, e=0) = x >= 9007199254740992 ? _norm(x/2, e+1) : x < 4503599627370496 ? _norm(x*2, e-1) : [x, e];
function _digits(m, acc=[]) = m < 10 ? concat([m], acc) : _digits((m - m % 10) / 10, concat([m % 10], acc));
function _istr(m) = chr([for (d = _digits(m)) 48 + d]);
function exact(x) = x != x ? "nan" : x == 1/0 ? "inf" : x == -1/0 ? "-inf" :
  x == 0 ? (1/x < 0 ? "-0" : "0") :
  let(s = x < 0 ? "-" : "", n = _norm(abs(x))) str(s, _istr(n[0]), "p", n[1]);
```

Scaling by 2 is exact, and `%` and the division of an exact multiple of 10 are exact below 2^53. The output on both binaries:

```
exact(0.1+0.2)="5404319552844596p-54"  exact(0.3)="5404319552844595p-54"  exact(1/3)="6004799503160661p-54"
exact(-0)="-0"  exact(5e-324)="4503599627370496p-1126"  exact(1.7976931348623157e308)="9007199254740991p971"
exact(PI)="7074237752028440p-51"  exact(version_num()) nightly="5438771579322368p-28" (=20261003)
```

Every value was checked in Python with `math.ldexp(m, e) == expected`, and all came out `True`. Recursion depth is at most about 1100 calls, with tail calls throughout.

## 3. Comparison semantics (c1.scad, ap.scad; identical on both unless noted)

```
undef==undef → true     nan==nan → false     nan!=nan → true     [nan]==[nan] → false
[1,2]==[1,2] → true     [1,2]==[1,2,3] → false     nested equal → true     [1]==1 → false
1=="1" → false   undef==false → false   true==1 → false   0==false → false   []==[] → true   []==undef → false
[1:3]==[1:3] → true     [1:3]==[1,2,3] → false     [1:1:3]==[1:3] → true
"abc"<"abd" → true  "B"<"a" → true (byte order)  [1,2]<[1,3] → true  [1,2]<[1,2,0] → true (lexicographic)
1<"a" → undef + WARNING "undefined operation (number < string)"   undef<1 → undef + WARNING   false<true → true
(function(x) x)==(function(x) x) → false;  f2=f1; f1==f2 → true   (identity, not structure)
is_num(0/0) → false   is_num(1/0) → true   is_list([1:3]) → false   is_bool(0) → false
len([1:3]) → undef + WARNING   len(5) → undef + WARNING
[1,2,3]-[1,2] → [0,0] (no warning)   norm([1,2,3]-[1,2]) → 0   [[1,2],[3,4]]-[[1,2]] → [[0,0]]
[1,"a"]-[1,"a"] → [0, undef] (no warning)   [1,2]*[1,2,3] → undef + WARNING (dot product checks length)
```

**Source.**

| Behaviour | 2021.01 | master |
| --- | --- | --- |
| Different types compare `false`; `undef==undef` is `true` | `src/value.cc:770` | `src/core/Value.cc:897-915` (`equals_visitor`) |
| List `==` is element-wise with a length check | `src/value.cc:709-720` | `src/core/Value.cc:818` |
| `<` is lexicographic, or `undef` on mixed types | `src/value.cc:728-741` | `src/core/Value.cc:841`, `:918-935` |
| Vector `-` truncates to the shorter operand | `src/value.cc:895-900` | `src/core/Value.cc:1075-1083` |
| `is_num` excludes `nan` | `src/func.cc:942-946` | `src/core/builtin_functions.cc:1087-1092` |

**Arithmetic.**

- Every number is a C++ `double`: `double` is the only numeric alternative in `Value::Variant` (`master:src/core/Value.h:414`).
- `9007199254740993 == 9007199254740992` is `true`. The nightly warns `Integer "9007199254740993" cannot be represented precisely`; 2021.01 is silent.
- Trig takes degrees and is exact at multiples of 30°, 45°, 60° and 90°:
  - `sin(30)==0.5`, `cos(90)==0`, `cos(60)==0.5`, `tan(45)==1`, `sin(45)==sqrt(2)/2`, `asin(0.5)==30` and `atan(1)==45` are all `true`.
  - `sin(360*1e6+30)==0.5` is `true`, because arguments are reduced modulo 360 before conversion.
  - Arguments of magnitude 2^52·360 or more return `nan`.
  - Code: `master:src/utils/degree_trig.cc:52-79`, `openscad-2021.01:src/degree_trig.cc:47,73`.
- `PI` is `math.pi` exactly (§2.5). Other results: `-7%3 = -1` (fmod), `[10,20,30][1.7] = 20` (truncating index), and `[..][-1]` or out-of-range indices give `undef` with no warning.

**Approximate comparison: requirements, not code.**

1. Reject a type mismatch. Use `is_num` for both, but test `x != x` first, because `is_num(nan)` is `false`.
2. For lists, require `len(a) == len(b)` and recurse. Never use `norm(a-b)`, because of the truncation shown above.
3. Use a combined tolerance, `abs(a-b) <= max(abs_tol, rel_tol * max(abs(a), abs(b)))`. A purely relative tolerance fails near 0 (`cos(89.999…)` style results), and a purely absolute one fails at large magnitudes.
4. Handle `inf == inf` explicitly, since `inf - inf` is `nan`.
5. Report the operands with `exact()` or a 17-digit format, never with `str()`.

## 4. Special variables and context (s1.scad, s2.scad)

```
                     2021.01                         2026.10.03
$fn,$fa,$fs,$t       0, 12, 2, 0                     0, 12, 2, 0
$vpr,$vpt,$vpd,$vpf  [0,0,0],[0,0,0],500,22.5        [55,0,25],[0,0,0],140,22.5
$children (top)      undef + WARNING                 undef + WARNING
$parent_modules(top) undef + WARNING                 undef + WARNING
version()            [2021, 1, 0]                    [2026, 10, 3]
version_num()        prints 2.02101e+7               prints 2.0261e+7 (== 20261003 true)
```

**`$preview`.**

| Run | `$preview` |
| --- | --- |
| Echo, CSG or PNG export | `true` |
| `--render` PNG | `false` |
| STL export | `false` |

This holds on both binaries. The rule is `canPreview(format) && renderer ∈ {OpenCSG, ThrownTogether}`: see `openscad-2021.01:src/openscad.cc:376-377`, `master:src/openscad.cc:685-689`, and `master:src/io/export.cc:167-171`, where `canPreview` covers AST, CSG, PARAM, ECHO, TERM and PNG. The defaults for `$fn`, `$fs`, `$fa`, `$t` and `$preview` are at `master:src/core/Builtins.cc:110-121`.

**Observing a module without geometry.** Example: `outer($fn=12){cube(1);sphere(1);}`, where `outer` sets `$myvar` and calls `inner()`. Inside `inner` the output is `$parent_modules=2`, `parent_module(0)="inner"`, `parent_module(1)="outer"`, `$children=0`, `$fn=12`, and `$myvar="set-by-outer"`. `outer` sees `$children=2`. Children run when `children(i)` is called: `probe(){echo("child0 runs");echo("child1 runs");}` prints both. A module that never calls `children()` still reports `$children=1`, and its children's echoes never run.

**What a test can observe.** It can see `echo` and `assert` inside the module, `$children`, `parent_module()`, `$parent_modules`, and `$` variables read by callees. It cannot see the module's geometry, the echo of another module as a value, or any return value. A module is a statement, and `module` cannot appear inside an expression.

## 5. Function and module surface

**Function literals.** These exist in 2021.01 and print as shown in §2.1. Closures capture the defining scope (`mk(3)(4) = 12`), and a recursive literal assigned at top level works (`fact(10)`). `apply(function(y) y*2, 21) = 42`. `is_function(f)` returns `true` for a literal and `false` for a named function: `is_function(named)` warns "unknown variable", because a named function is not a value. This holds on both binaries.

**Builtins.** 2021.01 registers 36 builtins (`openscad-2021.01:src/func.cc:985-1180`): `abs sign rands min max sin cos asin acos tan atan atan2 round ceil floor pow sqrt exp len log ln str chr ord concat lookup search version version_num norm cross parent_module is_undef is_list is_num is_bool is_string is_function`.
- RC1 and master add `textmetrics`, `fontmetrics`, `is_object`, `object`, `has_key`, `import` (a function), and `fragments` (`master:src/core/builtin_functions.cc:1287-1396`).
- On the 2026.10.03 binary, `textmetrics` is ungated and `fragments` is unknown.
- `chr` accepts a vector of code points (`chr([72,105])` gives `"Hi"`). `ord("☺")` is 9786. Strings iterate by code point (`[for (c="héllo") c]` gives 5 elements, and `"héllo"[1]` is `"é"`). `search("ll","hello")` returns `[2, 2]`, and `lookup(1.5, [[1,10],[2,20]])` returns `15`. `chr(0)` returns `""`.

**Language features.** `let` is sequential, and `each` works on lists and ranges. C-style `[for (a=0, b=1; a<5; a=a+1, b=b*2) b]` gives `[1, 2, 4, 8, 16]`, and `echo(...) expr` works inside functions. All of these behave the same on both binaries.

**Recursion and size limits.**

| Probe | 2021.01 | 2026.10.03 | Source |
| --- | --- | --- | --- |
| Tail-recursive `tail(999999)` | ok | ok | |
| Tail-recursive `tail(1000000)` | ok (`1e+6`) | `ERROR: Recursion detected calling function 'tail'` | 2021.01 `src/expr.cc:920`; master `src/core/Expression.cc:626` (`recursion_depth++ == 1000000`, which also counts the entry call) |
| Non-tail `nt(5000)` / `nt(8000)` at `ulimit -s` 8192 | ok / ERROR | ok / ERROR | Stack check: `master:src/platform/PlatformUtils-posix.cc:133-141` (limit = rlimit minus a buffer) |
| Module recursion `rec(100000)` | ERROR | ERROR, with `*** Excluding 12067 frames ***` | `master:src/core/UserModule.cc:94-98` |
| List-comprehension range of 999,999 / 1,000,000 elements | ok / `[]` + WARNING | ok / `[]` + WARNING | `openscad-2021.01:src/expr.cc:681`; `master:src/core/Expression.cc:821`; RC1 hard-codes `1000000`, and master names it `MAX_LIST_COMPREHENSION_STEPS` (`src/core/RangeType.h:21`) |
| Module `for` over 10,000 / 20,001 elements | skipped + WARNING | runs | 2021.01 `src/control.cc:82` with `MAX_RANGE_STEPS = 10000` (`src/value.h:49`); nightly caps at 1e6 (verified: a range of 1,000,000 warns) |
| C-style `for` comprehension | not probed | not probed | `counter++ == 1000000` gives "For loop counter exceeded limit", an abort (`master:src/core/Expression.cc:986`) |
| 10 × 999,999 nested comprehension | 0.70 s | 2.04 s | |

`time` measurements were taken on this host and are indicative only. The list length printed as `9.99999e+6`.

**Experimental features.**

| Feature | Status in RC1 / master | 2026.10.03 `--enable` | Use for a test library |
| --- | --- | --- | --- |
| `object-function` (`object`, `has_key`, `is_object`) | Promoted, ungated (`e0a27ff8`, 2026-11-11, #7097) | Gated | Structured results (name, verdict, operands) |
| `import-function` (`import()` of JSON) | Promoted (same commit) | Gated | Load golden data as values |
| `predictible-output` | Promoted (`7e0faf10`, 2026-11-17, #7229) | Gated | Determinism, area 1 |
| `vector-swizzle` | Still experimental (`openscad-2026.11-RC1:src/Feature.cc:34`, gate at `src/core/Expression.cc:388`) | Gated | None |
| `textmetrics` | Not gated | Not listed | None |
| `roof`, `lazy-union`, `discretization-by-error`, `ai-features`, `input-driver-dbus`, `vertex-object-renderers-indexing`, `python-engine` | Experimental (`openscad-2026.11-RC1:src/Feature.cc:28-46`) | Listed | None for in-language testing |

2021.01 has only `input-driver-dbus` and `lazy-union` (`openscad-2021.01:src/feature.cc:24-25`). Objects are therefore usable only from 2026.11 on: any release from RC1 on, or a nightly run with the flag. A library that needs 2021.01 cannot depend on them.

**Feature detection in-language** is noisy. Calling an absent builtin gives `WARNING: Ignoring unknown function` (with the nightly's gate, `Experimental builtin function 'object' is not enabled`) and returns `undef`. Under `--hardwarnings` that becomes fatal (area 1). `version_num() >= N` is silent but cannot see `--enable` flags.

## 6. Getting results out unambiguously

**Hazards demonstrated (h2.scad, identical on both):**

```
echo("SCADTEST|PASS|fake");                 → ECHO: "SCADTEST|PASS|fake"          (user code can forge a result line)
echo(str("x\nSCADTEST|FAIL|injected"));     → ECHO: "x
                                               SCADTEST|FAIL|injected"         (a line with no ECHO: prefix)
echo(msg = "a\", b = \"c");                 → ECHO: msg = "a", b = "c"         (field structure forged)
echo(["a, b", "c"]);                        → ECHO: ["a, b", "c"]
```

The other hazards come from sections above:

- `WARNING:`, `ERROR:` and `TRACE:` lines interleave in the same stream as the echoes.
- Assignments run before statements (§1.3).
- A `use`d library's assignment side effects echo once per call (§7).
- Numbers lose precision (§2.3).
- Warning text changed between versions, for example `'x'` versus `"x"` around names and the longer "could not be converted: argument 0: expected …" messages. A runner should not parse warning bodies.

**Mechanisms verified on both binaries:**

- **Escaping in the language.** Run `chr([for (c = s) each (c == "\"" ? [92,34] : c == "\\" ? [92,92] : c == "\n" ? [92,110] : c == "\r" ? [92,114] : c == "\t" ? [92,116] : [ord(c)])])` on every user-derived string. It turns `"a\"b\\c\nd\te☺"` into one line, `"a\"b\\c\nd\te☺"`, with escapes the runner can reverse. Control characters other than those listed would also need mapping; `chr(1)` is emitted raw.
- **Numbers.** Format them with `exact()` (§2.5), or report only the boolean.
- **Nonce.** Pass `-D '$scadtest_nonce="…"'` and read it in a helper loaded with `use`. That works (`ECHO: "SCADTEST r4nd0m PASS t1"`), because `$` variables are dynamic. Because `-D` text is appended to every parsed file (`openscad-2021.01:src/ModuleCache.cc:100`, `master:src/core/SourceFileCache.cc:108`), even a plain `-D scadtest_nonce=…` is visible inside used libraries. It also overrides any library variable with the same name: `-D libconst=-1` changed `libfn()` from 42 to -1 on both binaries. Any `-D` name must therefore be namespaced so it cannot collide with library variables.

**Design direction (not a decision):**

- Emit exactly one `echo(<single escaped string>)` per check, so the line has the form `ECHO: "<prefix> <nonce> <seq> <verdict> <escaped name> <exact operands>"`.
- The runner accepts only lines that start with `ECHO: "<prefix> <nonce> `. It counts results against an expected total, which the file emits in a final summary line or declares up front.
- The runner treats any `ERROR:` line, or a missing summary line, as an abort, so the remaining checks count as not run, not as passed.
- User-forged lines fail because the nonce is unknown to the user's code. Code that is `include`d, or that reads `$` variables, could still read the nonce, so the nonce resists accidents, not adversaries.

## 7. `use` versus `include` (ui/ fixtures, identical on both)

The library under test, `lib.scad`, has a top-level `echo`, `libconst = 42`, `side = echo("lib assignment evaluated") 7`, the functions `libfn()`, `readsdollar()` (returns `$tol`), `readscaller()` (returns `callervar`) and `helper()`, a module `libmod`, and a top-level `cube`.

| | `use <lib.scad>` | `include <lib.scad>` |
| --- | --- | --- |
| Library's top-level `echo` and `cube` | Do not run | Run, after all assignments |
| Library's top-level assignments | Re-evaluated on **every** call into the library: `"lib assignment evaluated"` printed 5 times for 5 calls | Evaluated once, merged into the caller's scope |
| Library variable `libconst` seen by the test | No: `undef` + WARNING | Yes: `42` |
| Library function reading the caller's plain `callervar` | `undef` + WARNING | `"caller"` |
| Library function reading the caller's `$tol` | `0.5`; `let($tol=0.1)` and `readsdollar($tol=0.2)` also propagate | `0.5` |
| Name collision: `use <lib>; use <helpers>` | `helpers` wins (the later `use` is inserted at the front) | Later definition wins, with a WARNING (as with `x` in e1) |
| Local definition against a used one | Local wins | Not applicable |

Source:

- **Per-call re-evaluation.** Each function or module lookup through `use` creates a fresh `FileContext` for the library (`master:src/core/ScopeContext.cc:91-103`, `:118-131`; `openscad-2021.01:src/modcontext.cc:187-191`).
- **Front insertion.** A later `use` is inserted at the front of the library list (`master:src/core/SourceFile.cc:84-86`, `openscad-2021.01:src/FileModule.cc:74-77`).
- **Builtin parent.** A used library's context parent is the builtin context, so the caller's plain variables are not in scope. `$` variables resolve dynamically through the call stack.

Consequences for a test helper library:

- Load the helper with `use`, so it cannot collide with the variables of the library under test. Its function and module names can still shadow, or be shadowed by, the library under test depending on the order of the `use` lines. Prefix every helper name, such as `scadtest_*`.
- Configuration has to reach helpers through `$` variables or function arguments, not plain globals.
- Testing a library's top-level constants requires `include`. Including it also runs the library's top-level geometry and echoes, which add noise.
- A library with expensive or echoing top-level assignments, loaded with `use`, multiplies that cost per call.

## Unverified / open

- Exit status and stream routing when an `assert` fails. Every run here exited 0 in echo-export mode with the `ERROR` in the echo file, and stderr was empty. Area 1 owns this.
- Behaviour of `--hardwarnings` with the warning-as-`undef` cases in §1.4 and §3. Area 1 owns this.
- The C-style `for` 1e6 cap (`master:src/core/Expression.cc:986`) is cited but was not run.
- The non-tail recursion limit was measured only at `ulimit -s 8192`. Its exact value and its scaling with the stack size were not bisected.
- Whether `$vpr`, `$vpd` and similar change under `--camera` or `--viewall` was not probed (area 3).
- GUI `$preview` is from source only (`openscad-2021.01:src/mainwin.cc:1808,1839`). No GUI was run.
- Whether 2026.11 final keeps `object` and `import` ungated. RC1 and master do.
- `echo(1e400)` alone prints `ECHO: ` with no argument, while every other use of the `1e400` literal is a parse error. The cause was not investigated.
- Objects: `o == object(...)` with equal fields gave `true` on the nightly with `--enable`. Key order, and equality with keys inserted in a different order, were not tested.

Fixtures: `fixtures/02/` (`run.sh` runs both binaries).
