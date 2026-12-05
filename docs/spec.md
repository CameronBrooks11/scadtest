# scadtest v1 specification (draft 2)

Status: draft 2, 2026-12-05. §12 records what changed from draft 1 and why.
The milestone-0 spike (`research/06-spike.md`) proved the mechanisms on
2021.01, 2026.10.03 and 2026.11-RC1. The facts behind the spec are in
`research/00`–`06`; F-numbers refer to `research/05-synthesis.md` §1.

> **scadtest**: a native test framework for OpenSCAD. It checks values, expected
> failures and measured geometry, using the real `openscad` binary as the
> authority.

Decided:

- the runner is Python, standard library only;
- tests are written only in `.scad`;
- value tests run on 2021.01, 2026.11 and nightlies, and geometry checks need
  exact ASCII STL;
- `set` ships in v1.

## 1. Scope

scadtest establishes whether OpenSCAD code meets requirements its author
declared. It checks:

- **values**: function results, exactly or within a tolerance;
- **expected failures**: bad input refused by the user's own `assert`, with the
  user's own message;
- **geometry**: that a part renders and is closed, its volume, size and shell
  count, and whether two parts are disjoint, overlapping, or clear of each
  other by at least a gap.

It is not a build system, a geometry engine, or a parser for OpenSCAD. Not in
v1: images, mesh goldens, coverage, CSG-structure assertions, `--summary`
JSON, plugins, contact predicates (§5.3), and more than one geometry check per
case.

## 2. Architecture

| Layer | What | Stability |
| --- | --- | --- |
| Public `.scad` API | `scadtest.scad`: the `st_*` modules (§3–5) | Stable, semver |
| Protocol | Versioned result records on the echo stream (§6) | Versioned (`scadtest/1`) |
| Python core | Discovery, process control, decoding, comparison, mesh measurement, verdicts, reports (§7–9) | Internal |

- The `.scad` side is thin. It **reports what it was given and decides
  nothing.**
- All comparison semantics live in Python. There they can be tested without
  OpenSCAD.
- The decoder, the comparator, the mesh analyser and the verdict logic are
  each unit-tested on their own.

## 3. Writing tests

A test file is named `test_*.scad` or `*_test.scad` and starts with
`use <scadtest.scad>`. The runner puts `scadtest.scad` on `OPENSCADPATH`.

- **Reserved names:** modules and functions starting `st_`, and variables
  starting `$st_`. Every public name carries the prefix because, under `use`,
  the later definition of a name wins (research/02 §8).
- **Cases.** `st_case(name, fails=undef, set=undef) { … }` declares one case.
  The runner runs each case as its own `openscad` process.
  - A file with no `st_case` is one implicit case. It may hold value checks
    only.
  - These are declaration errors: two cases with the same name in a file, a
    case inside another case, two checks with the same name in a case, and a
    geometry check outside a case.
- **Checks** are modules and never assert (F3). Each one emits one record, and
  evaluation carries on.

## 4. Value checks

```openscad
use <scadtest.scad>
use <../gears.scad>

st_eq("pitch radius", pitch_radius(teeth=20, mod=2), 20);
st_approx("involute end", involute(30), [0.5, 0.0898], abs=1e-4);
st_true("teeth fit", teeth_fit(20, 2));
```

| Module | Passes when |
| --- | --- |
| `st_eq(name, actual, expected)` | The two are equal under OpenSCAD's equality (below) |
| `st_approx(name, actual, expected, abs=0, rel=0)` | Same shape and types. Each number pair satisfies `|a−e| ≤ max(abs, rel·|e|)`; every other element is equal |
| `st_true(name, value)` | `value` is the boolean `true` |

**Equality**, implemented in Python to match OpenSCAD:

- **Types are strict:** `true ≠ 1`, `"1" ≠ 1`, and `undef` equals only
  `undef`. A check whose expected value is not `undef` fails on an `undef`
  actual. That catches unknown functions, which only warn (F11).
- **Lists:** equal length, compared element by element and recursively.
  Vector arithmetic in OpenSCAD truncates silently, so a mismatched length is
  reported before anything is compared (F11).
- **Numbers:** compared exactly as doubles. `-0 == 0`; `nan` equals nothing,
  itself included. `inf` equals only an `inf` of the same sign.
- **`st_approx` on numbers:**
  - `inf` passes only against the same infinity, and `nan` never passes.
  - `abs` and `rel` must be finite and ≥ 0, with at least one of them > 0.
    Anything else is a declaration error, never a silent exact compare.
- **Unsupported types:** ranges, function literals and objects, as operands,
  are a declaration error in v1.
- **Reports** show both operands in exact form, so `0.30000000000000004` is
  shown as that and not as `0.3` (F10).

## 5. Geometry checks

Geometry checks appear only in a case, at most one per case, and the case holds
no other geometry. The runner exports **stages** of the case to ASCII STL with
`$preview = false` (F13) and measures them (§8). Every tolerance is explicit
and absolute. Length tolerances and volume tolerances are separate arguments,
and v1 has no default tolerances: the defaults wait for evidence (§11).

**Choosing a tolerance.** The engines move vertices, so a measured volume is
exact serialisation of approximate geometry (research/03, research/06):

- CGAL snaps every coordinate to a 2^-20 grid (about 9.5e-7). Parts that
  should just touch can come back overlapping by up to about
  `contact area × 2^-20`, for example 9.5e-5 on a 100 × 100 face. A `vol_tol`
  of about twice that is safe.
- Manifold is exact down to about 1e-11 of the model's size, then collapses
  the sliver to zero volume. Its noise is far below any practical `vol_tol`.
- `len_tol` needs to cover the 2^-20 snap on CGAL, and the part's own
  faceting (`$fn`, `$fa`, `$fs`) for curved parts.

### 5.1 One part

```openscad
st_case("holder renders") st_render("holder") holder();
st_case("holder size")
    st_measure("holder", size=[25.3, 25.3, 7.4], len_tol=0.01, shells=1) holder();
```

| Module | Passes when |
| --- | --- |
| `st_render(name) { part }` | The part is not empty and is **closed** |
| `st_measure(name, volume=, vol_tol=, size=, len_tol=, shells=, closed=true) { part }` | Every stated property matches within its tolerance |

- **`volume` and `size`** each need their tolerance. `size` is the bounding-box
  extent `[dx, dy, dz]`.
- **`shells`** counts boundary surfaces: triangles joined through shared edges.
  A solid with a sealed internal cavity has 2 shells but is 1 physical piece.
  v1 measures shells, not pieces, and says so.
- **`closed`** means every directed edge has exactly one opposite edge. That is
  a closed, consistently oriented surface. It does **not** guarantee that the
  surface doesn't intersect itself, or that it is manifold at vertices.

### 5.2 Two parts

```openscad
st_case("cell clear of holder") st_disjoint("cell", vol_tol=1e-6) { holder(); cell(); }
st_case("lip stops cell")
    st_overlap("lip", min_volume=1e-3) { holder(); translate([0, 0, -0.1]) cell(); }
st_case("neighbour clearance") st_clearance("dovetail", gap=0.1, vol_tol=1e-6) { holder(); neighbour(); }
```

The first child is A and the second is B. Every two-part check runs three
stages: **A alone**, **B alone**, then the **combination**. A and B must each
be non-empty and closed, or the check is an `error`. Without that, an empty
operand would make "disjoint" pass vacuously.

| Module | Combination | Passes when | What it guarantees |
| --- | --- | --- | --- |
| `st_disjoint(name, vol_tol)` | A∩B | `vol(A∩B) ≤ vol_tol` | No overlap above `vol_tol`. **Touching passes.** |
| `st_overlap(name, min_volume)` | A∩B | `vol(A∩B) ≥ min_volume > 0` | At least that much interpenetration |
| `st_clearance(name, gap, vol_tol)` | A ∩ minkowski(B, cube(2·gap, center=true)) | Volume ≤ `vol_tol` | With `vol_tol = 0` on exact geometry, distance(A, B) ≥ `gap`: the cube contains the ball of radius `gap`. With `vol_tol > 0`, only approximately. Slow: about 20× an intersection (F17). |

"The lip stops the cell" is written as the author moving the part and asking
for overlap, as battpack already does. It is not a contact predicate.

### 5.3 Deliberately absent

- **Contact.** Testing contact with six ±ε axis shifts misses edge contact.
  Verified 2026-12-05 on 2026.10.03: two cubes meeting only along an edge,
  with B shifted ±1e-3 along all six axis directions, still intersect at
  volume 4.2e-15. Contact needs semantics that can be stated before it ships.
- **Swept motion** ("B can slide by d"). Testing discrete positions does not
  establish that the path between them is free.

## 6. Protocol `scadtest/1`

Every record is one `echo` of one string, which OpenSCAD prints as
`ECHO: "<record>"`:

```
record   = "scadtest/1" SP nonce SP kind *(SP field)
nonce    = 1*32(ALPHA / DIGIT)                ; from -D $st_nonce, random per run
kind     = "case" / "enter" / "check" / "geom" / "decl" / "end"
field    = value
value    = "u"                                ; undef
         / "t" / "f"                          ; booleans
         / "n:" num
         / "s:" *schar                        ; string, code points escaped
         / "[" [ value *("," value) ] "]"     ; list
         / "x:" 1*ALPHA                       ; unsupported type, named (range, function, object)
num      = ["-"] 1*DIGIT "p" ["-"] 1*DIGIT    ; integer mantissa × 2^exponent, exact
         / "inf" / "-inf" / "nan" / "-0"
schar    = ALPHA / DIGIT / "." / "_" / "-"
         / "~" 1*6HEXDIG ";"                  ; any other code point, e.g. "~20;" for space, "~20ac;" for €
```

- **No raw quote, backslash, newline, comma, bracket, space or `%` appears in
  a field**, so a user's string cannot break a record (F10). OpenSCAD's `ord()`
  returns Unicode code points, not bytes: verified on both binaries,
  `ord("€") = 8364` and `len("€") = 1`. So escaping is per code point.
- **Records:**
  - `case <name> <fails> <set>`: declared, in list mode.
  - `enter <name>`: the selected case started, in run mode.
  - `check <op> <name> <actual> <expected> <abs> <rel>`, where `op` is `eq`,
    `approx` or `true`. Unused fields are `u`.
  - `geom <pred> <name> <args…>`: the declaration of a geometry check.
  - `decl <message> <args…>`: a declaration error the library detected,
    such as a nested `st_case`. The runner reports it as `error`.
  - `end`: printed by the runner's wrapper.
- **Record order.** Records carry no sequence number: OpenSCAD has no mutable
  state to count with. The runner numbers records as they arrive.
- **Echo lines without the prefix** are user output. They are passed through to
  the report and never parsed.
- **Errors:**
  - A line that has the prefix and this run's nonce but does not parse is a
    **protocol error**.
  - A prefixed line with a different nonce is reported as a probable forgery.
    It is an error.

## 7. Discovery and runs

1. **List pass.** The runner runs each test file once with `$st_mode="list"`.
   `st_case` emits its `case` record and skips its children. Checks outside a
   case emit records in this pass, and those become the implicit case's
   results.
2. **Run pass.** One process per selected case, with `$st_mode="run"` and
   `$st_case="<name>"`.
   - The selected case must emit `enter`. If it doesn't, for example because
     `set` changed which cases a conditional declares, the result is an
     `error`.
   - A geometry check adds `$st_stage` = `a`, `b` or `ab`, one process per
     stage. `st_render` and `st_measure` use one stage.
3. **No stray geometry.** A file with geometry cases is also rendered with no
   case selected, and that render must be empty. If it is not, the file gets
   an `error`, and so does each of its geometry cases: the stray geometry was
   in every stage they measured. A `set` can change what lies outside the
   cases, such as `if (show) cube(1);`, so there is one render for each
   distinct `set` among the file's geometry cases, and each judges the cases
   that share its `set`.
4. **Wrapper.** The runner never runs the test file directly. It writes a
   wrapper in the run's temporary directory: `include <ABSOLUTE/test_x.scad>`
   followed by the `end` record.
   - Verified on 2021.01 and 2026.10.03: the test's relative `use` and
     `include` still resolve, and `end` prints after the test.
   - `end` proves that **evaluation** finished. It says nothing about the
     export; §9 decides that separately.
5. **`set`.** `set=[[name, value], …]`:
   - **Encoding.** Each pair goes to `-D name=<literal>`, in every process of
     the case: its run and each geometry stage.
     - Numbers use Python `repr`, which OpenSCAD parses exactly (research/02);
       inf, -inf and nan are `1/0`, `-1/0` and `0/0`.
     - Strings get OpenSCAD escapes, and lists are encoded recursively.
     - `undef`, booleans, numbers, strings and lists of them can be passed.
       Functions, ranges and other types are a declaration error.
     - Verified on 2021.01 and 2026.10.03 by echoing each value back exactly:
       subnormals, the largest double, `-0.0`, inf and nan, and strings with
       quotes, backslashes, control characters, `€`, emoji and `%1d`.
   - **Validation.** Every name must be a top-level assignment of the test file
     or a file it `include`s. An unknown name is a declaration error of that
     case, because OpenSCAD silently ignores an unknown `-D` (F8).
     - The runner reads the names from one `.ast` export of the wrapper per
       file that uses `set`, run in list mode. The export inlines `include`d
       files, leaves `use`d ones out, indents every body and keeps strings
       escaped, so a line starting `name = ` is a top-level assignment.
       Verified two `include` levels deep on 2021.01, 2026.10.03 and
       2026.11-RC1, which print the same `.ast`.
     - `set` is a list of `[name, value]` pairs with distinct names. Names
       starting `$st_` are refused.
   - **`use`d libraries.** `-D` is pasted into every file, `use`d libraries
     included (F8). So a `set` name that a used library also assigns changes
     there too. A name that only a used library assigns is refused, because the
     `.ast` check cannot see it: assign it in the test file as well, or
     `include` the library.
6. **Environment.** Each process gets its own isolated configuration. **It is
   not a sandbox:** OpenSCAD can still read any file the user can.
   - a fresh temporary directory, deleted afterwards;
   - `HOME` set to a temporary directory, so the user's library folder is not
     searched;
   - `OPENSCADPATH` = scadtest's library directory, then each `--path` in
     order;
   - `LC_ALL=C`;
   - never `-q` (F6, F7).
7. **Exports.**
   - Value cases: `--export-format echo -o -`, which needs no geometry (F2).
   - Geometry stages: `--export-format asciistl -o <tmp>/stage.stl`, reading
     both output streams.

## 8. Measurement

- **Parsing.** ASCII STL is parsed in Python. Vertices are welded by their
  exact text, which works because the export deduplicates them (research/03
  §3).
- **Volume** is a sum of signed tetrahedra taken about the mesh's first vertex,
  added with `math.fsum`.
- **Bounding box** is the minimum and maximum over the vertices.
- **Shells** are union-find over triangles that share an edge.
- **Closed** means every directed edge has exactly one opposite edge (§5.1).
- **Exact export, not exact geometry.** ASCII STL serialises the engine's
  output losslessly. That does not make the CSG operations exact, and the
  docs say so.
- **Capability probe**, run once per binary before any geometry:
  - export a small fixed set of shapes and check that each coordinate reads
    back exactly;
  - use dyadic coordinates on the 2^-20 grid that need more than 6
    significant digits, for example `1000 + 2^-10`. Every engine keeps
    these exactly, so the probe tests the export, not the engine
    (research/06);
  - do it under the backend actually selected;
  - if any check fails, every geometry case is `unsupported`, naming the
    version and the reason (F15). It is never a pass.

## 9. Verdicts

Each case gets exactly one verdict; the first matching row decides:

| # | Condition | Verdict |
| --- | --- | --- |
| 1 | Killed at the deadline | `timeout` |
| 2 | Exit status outside what this mode allows: echo mode allows 0; a geometry stage allows 0, or 1 with only `Current top level object is empty`; any signal or crash is outside | `error` |
| 3 | A malformed or forged record, or a declaration error | `error` |
| 4 | Expected-failure case: `pass` only if it stopped on `ERROR: Assertion … failed:` whose message contains `fails`, with no failed check before it and, under `--warnings error`, no warning before it. Everything else, including no error at all, is `fail` | `pass` or `fail` |
| 5 | Any `ERROR` line | `error` |
| 6 | Run pass, no `enter` record | `error` |
| 7 | No `end` record | `incomplete` |
| 8 | Zero checks | `fail` |
| 9 | A `WARNING` or `DEPRECATED` line, under `--warnings error` | `fail` |
| 10 | A geometry stage with an `ERROR` line, a missing file, or an operand empty or not closed | `error` |
| 10a | A geometry check on a binary that fails the capability probe (§8) | `unsupported` |
| 11 | Any check fails | `fail` |
| 12 | Otherwise | `pass` |

- Message lines are classified by a known prefix at the start of the line.
  A line with no known prefix continues the previous message (research/04
  principle 3).
- The exit status is judged on its own (row 2). Diagnostics never override it,
  apart from the one known case: a geometry stage that exits 1 on an empty
  result.
- `WARNING` lines in a geometry stage come from the geometry engine, not the
  test: CGAL warns `Object may not be a valid 2-manifold` for parts that
  touch. They are reported as notes and do not fail the check. The test's
  own warnings are judged in its echo run (row 9), which evaluates the same
  code.

## 10. CLI

```
scadtest [PATH …] [-k SUBSTR] [--path DIR]… [--openscad BIN] [--backend NAME]
         [-j N] [--timeout SEC] [--warnings error|allow]
         [--report FILE.json] [--junit FILE.xml] [--list] [--lib] [--version]
```

- `PATH` is a file or a directory, searched recursively. The default is
  `tests/`.
- `-k` selects cases whose `file::case` contains `SUBSTR`.
- `--path` adds a library directory to `OPENSCADPATH`, for example BOSL2.
- `--openscad` names the binary. Without it the runner uses `$OPENSCAD`, then
  `openscad` on `PATH`.
- `--backend` is passed through only when given.
- `-j` runs that many processes in parallel. The default is 1. Reports are
  always ordered by file, then by declaration order.
- `--timeout` is the deadline per process, default 120 s; the process is
  **killed** when it passes it.
- `--lib` prints the directory that holds `scadtest.scad`.
- `--list` prints the discovered cases and exits.
- **Reports:**
  - A human-readable report, with expected, actual and delta in exact form.
  - `--report` writes the same as standard JSON: no bare `NaN` or `Infinity`,
    numbers as `{"exact": "…p…", "approx": "…"}`. It is stamped with the
    OpenSCAD version, backend, scadtest version and protocol version.
  - `--junit`, added in milestone 1.x.

| Exit | Meaning |
| --- | --- |
| 0 | Every selected case passed |
| 1 | At least one `fail` |
| 2 | No `fail`, but at least one `error`, `incomplete`, `timeout` or `unsupported` (nothing was proven for those cases) |
| 5 | No test files found, or `-k` matched nothing |
| 64 | Usage error |

## 11. Versions, platforms, milestones

- **Versions.**
  - Values, cases, expected failures and `set` use only features 2021.01
    already has: `echo`, `assert`, `let`, `each`, `chr`/`ord`, `$` variables
    and `include`.
  - Geometry needs the capability probe (§8). Nothing else branches on the
    version.
  - The project's own CI runs on 2021.01 (apt, version asserted), the 2026.11
    RC or final (pinned by checksum), and a pinned nightly. Each is bumped on
    purpose.
- **Platforms:** Linux and macOS in v1. Windows is untested until CI covers it:
  the absolute `include` path in the wrapper is the known risk.
- **Packaging:**
  - `scadtest` on the personal account.
  - One Python ≥ 3.11 package with no runtime dependencies, which bundles
    `scadtest.scad`.
  - The name is free on PyPI and crates.io as of 2026-12-05.
  - Versioning is SemVer over the public `.scad` API, the CLI and the JSON
    report. The protocol keeps its own version, `scadtest/N`. The policy is
    in `CHANGELOG.md`.
- **Milestones:**

  | Milestone | Contents |
  | --- | --- |
  | 0. Spike | Number and string encoding over a corpus, on both binaries; `st_case` list and run modes; the wrapper and `end` record; the stage mechanism; the capability probe |
  | 1. Core | Value checks, cases, expected failures, discovery, `-k`, timeouts, warnings, exit codes, the human and JSON reports, the self-test fixtures (§11.1) |
  | 2. Geometry | `st_render`, `st_measure`, `st_disjoint`, `st_overlap`, `st_clearance`, the STL analyser, the probe. Default tolerances still need evidence, so none ship. |
  | 3. `set` | Encoding, `.ast` validation, the `enter` check. **v1 is complete here.** |
  | v1.x | JUnit XML, value goldens, contact semantics, several geometry checks per case |

### 11.1 Self-tests

Every verdict in §9 and every check kind has a fixture that must produce it.
That includes each known trap:

- touching parts, which pass `st_disjoint` by design and must fail
  `st_overlap`;
- an empty operand;
- `undef == undef`;
- a vector of the wrong length;
- `nan`;
- `true` against `1`;
- a forged record;
- a stale output file;
- the nightly exporting geometry after a failed assert (F4);
- an expected failure that fails for the wrong reason;
- an unknown `set` name;
- a crash after `end`;
- a duplicate case name.

A change that lets any of those fixtures pass when it should fail breaks the
suite (research/04 principle 17).

## 12. Changes from draft 1

- **Geometry checks only promise what they measure.** Draft 1's `st_probe`
  is replaced by `st_disjoint`, `st_overlap` and `st_clearance`. Its `clear`
  passed touching parts, and its axis shifts missed edge contact (§5.3).
  Contact and `free` are dropped until their semantics can be stated.
- **Two-part checks** export and validate A and B on their own first, so an
  empty operand cannot make a check pass.
- **One geometry check per case**; `st_render` is added.
- **`shells` replaces `pieces`**, and `closed` is defined narrowly.
- **No default collision tolerance.** Volume and length tolerances are
  separate.
- **The verdict table judges the exit status separately.** `end` proves only
  that evaluation finished, not the export. Added: the expected-failure
  conditions, protocol and forgery errors, and exit 5.
- **No sequence number**: OpenSCAD has no mutable state to count with.
  Records carry a protocol version instead.
- **Comparison moves to Python**, with OpenSCAD's type-strict equality.
  Unsupported types are named.
- **Code points, not bytes, are escaped**, verified with `ord("€")`. The
  grammar is in the spec.
- **Goldens move to v1.x.** A golden from another OpenSCAD version will be a
  record of where it came from, not a mismatch.
- **`set` stays in v1**, as milestone 3. Customizer-style libraries are
  tested through `-D` matrices, and explicit arguments do not cover them. The
  `enter` record catches a case that a `set` value stops from being declared.
- **Clarified:** `--path`, `--lib`, reserved names, the "isolated
  configuration, not a sandbox" wording, deterministic report order, and the
  supported platforms.

**From the milestone-0 spike** (`research/06-spike.md`):

- **The escape character is `~`, not `%`.** On 2021.01, echoing `%`
  followed by a digit aborts with exit 134.
- **The record prefix and the kind are written unescaped.**
- **The probe uses dyadic coordinates**, because CGAL snaps to 2^-20 and
  Manifold snaps relative to model size.
- **Every "all items OK" check also asserts the item count.** The spike's
  own round-trip check once passed on zero records.
