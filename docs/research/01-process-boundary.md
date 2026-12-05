# 01 — The process boundary

What a test runner can observe from outside an `openscad` process: exit codes,
streams, message kinds and their format, `--hardwarnings`, how far a run gets
after an error, inputs, library resolution, determinism and cost.

Binaries and refs used throughout:

| Label | What | Identity |
| --- | --- | --- |
| **S** | `openscad-stable` → `/usr/bin/openscad` (apt) | `--version`: `OpenSCAD version 2021.01` |
| **N** | `openscad`: the 2026.10.03 nightly snapshot (extracted AppImage) | `--info`: `OpenSCAD Version: 2026.10.03 (git 9899c745)` |
| `2021.01` | tag `openscad-2021.01` | |
| `9899c745` | the commit N was built from (2026-10-03); ancestor of RC1 | |
| `RC1` | tag `openscad-2026.11-RC1` (`2127234b`, 2026-11-22) | |
| `master` | `da3cfdd2` (2026-12-04) | |

Source citations are `path:line@ref`. Several relevant fixes landed **after**
N was built; where N and master differ, both are given. Every behavioural
claim was run on both S and N on Linux, with `OPENSCADPATH` set to the user
library directory (`~/.local/share/OpenSCAD/libraries`) unless the command
says otherwise.

## What a runner must do

1. **Never trust the exit code alone.** A failed `assert`, a recursion error, an
   undefined function/module/variable, and a missing `use`/`include` all exit
   **0** for `echo`/`csg`/`ast`/`term` on both S and N. Exit status reflects
   only: parse failure, CLI errors, `--hardwarnings` (N only for evaluation
   warnings), and "top level object is empty / wrong dimension" for mesh and
   2D exports (matrix A).
2. **Parse the message stream and fail on any `ERROR:` line** (and decide a
   policy for `WARNING:`). A failed assert prints
   `ERROR: Assertion '<expr>' failed: <msg> in file <f>, line <n>` followed by
   `TRACE:` lines (§2).
3. **Use `--export-format echo -o -`** (or `-o x.echo`): every message (ECHO,
   WARNING, ERROR, TRACE, DEPRECATED, and even "Can't open input file" /
   "Can't parse file") goes to that one stream, in emission order; stderr
   stays empty (0 of 120 echo-format runs wrote stderr). Echo export skips
   geometry evaluation, so it is also the cheapest mode (§2, §7).
4. **One process stops at the first evaluation error.** After a failed assert
   (top level, module, function, loop or assignment) nothing further is
   evaluated: no later `echo`, no later assert. One process can report **at
   most one** assertion failure; collecting several failures needs several
   processes, or tests that report without `assert` (§4).
5. **Do not use `-q`.** It drops ECHO, WARNING and TRACE lines, including from
   the echo file; only `ERROR:` survives (§2).
6. **Do not treat a mesh export's exit 0 as "no error" on N.** N keeps the
   geometry instantiated before an error and exports it: a file with
   `cube(1); m();` where `m()` asserts exports one cube with exit 0. S
   discards everything and exits 1 (§4).
7. **Pin library resolution.** `use`/`include` search: the including file's
   directory, then each `OPENSCADPATH` entry in order, then
   `$HOME/.local/share/OpenSCAD/libraries`, then the build's bundled
   `libraries` dir (N bundles MCAD). A missing library is only a `WARNING` and
   exits 0. A runner should set `OPENSCADPATH` explicitly and consider
   `HOME` (§6).
8. **Prefer a test file on disk over stdin.** With `-` as input, relative
   `use`/`include` resolve against the process cwd, and messages say
   `in file <stdin>` (§5, §6).
9. **Delete the output file before each run.** A failed mesh export leaves a
   previous file untouched (§8).
10. **Startup is cheap:** ~24 ms (S) / ~35 ms (N) per trivial process; echo and
    csg output are byte-stable across runs, cwd and locale (§7).

## Matrix A — exit codes

Fixtures (all 3D unless the column is 2D; the 2D set replaces `cube(1)` with
`square(1)`). Each `echo(...)` marks progress.

| Fixture | Content (one statement per line) |
| --- | --- |
| clean | `echo("start"); cube(1); echo("end");` |
| warning | `echo("start"); echo(undefined_var_x); cube(1); echo("end");` |
| assert_top_before | `echo("start"); assert(false, "boom-top-before"); echo("after-assert"); cube(1); echo("end");` |
| assert_top_after | `echo("start"); cube(1); echo("mid"); assert(false, "boom-top-after"); echo("after-assert"); translate([3,0,0]) cube(1); echo("end");` |
| assert_module | `module m() { echo("in-m"); assert(false, "boom-module"); echo("in-m-after"); }` `echo("start"); cube(1); m(); echo("after-m"); translate([3,0,0]) cube(1); echo("end");` |
| assert_function | `function f() = assert(false, "boom-function") 1;` `echo("start"); cube(1); echo(f()); echo("after-f"); translate([3,0,0]) cube(1); echo("end");` |
| parse_error | `echo("start"); cube(1); echo("end")` `cube(` |
| missing_include | `include <does_not_exist.scad>` + clean |
| missing_use | `use <does_not_exist.scad>` + clean |
| undef_function | `echo("start"); echo(no_such_function(1)); cube(1); echo("end");` |
| undef_module | `echo("start"); no_such_module(); cube(1); echo("end");` |
| echo_only | `echo("start"); echo("end");` |
| empty_geom | `echo("start"); difference() { cube(1); cube(2, center=true); } echo("end");` |
| recursion_function | `function r(n) = 1 + r(n + 1);` `echo("start"); cube(1); echo(r(0)); echo("end");` |
| recursion_module | `module rm(n) { rm(n + 1); }` `echo("start"); cube(1); rm(0); echo("end");` |

Format groups (within each group the exit code was identical for every
fixture, binary and `--hardwarnings` setting — checked programmatically):

- **text**: `-o x.echo`, `--export-format echo -o -`, `-o x.csg`, `-o x.ast`, `-o x.term`
- **mesh/2D**: `-o x.stl`, `--export-format asciistl`, `--export-format binstl`, `-o x.off`, `-o x.3mf`, and for the 2D set `-o x.svg`, `-o x.dxf`
- **png**: `-o x.png`

`hw` = `--hardwarnings`.

| fixture | S text | S mesh | S png | S+hw text | S+hw mesh | N text | N mesh | N png | N+hw text | N+hw mesh | N+hw png |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| clean | 0 | 0 | 139 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| warning | 0 | 0 | 139 | **0** | 1 | 0 | 0 | 0 | 1 | 1 | 1 |
| undef_function | 0 | 0 | 139 | **0** | 1 | 0 | 0 | 0 | 1 | 1 | 1 |
| undef_module | 0 | 0 | 139 | **0** | 1 | 0 | 0 | 0 | 1 | 1 | 1 |
| missing_include | 0 | 0 | 139 | 1 | 1 | 0 | 0 | 0 | 1 | 1 | 1 |
| missing_use | 0 | 0 | 139 | 1 | 1 | 0 | 0 | 0 | 1 | 1 | 1 |
| assert_top_before | **0** | 1 | 139 | 0 | 1 | **0** | 1 | 0 | 0 | 1 | 0 |
| assert_top_after | **0** | 1 | 139 | 0 | 1 | **0** | **0** | 0 | 0 | **0** | 0 |
| assert_module | **0** | 1 | 139 | 0 | 1 | **0** | **0** | 0 | 0 | **0** | 0 |
| assert_function | **0** | 1 | 139 | 0 | 1 | **0** | **0** | 0 | 0 | **0** | 0 |
| recursion_function | **0** | 1 | 139 | 0 | 1 | **0** | **0** | 0 | 0 | **0** | 0 |
| recursion_module | **0** | 1 | 139 | 0 | 1 | **0** | **0** | 0 | 0 | **0** | 0 |
| echo_only | 0 | 1 | 139 | 0 | 1 | 0 | 1 | 0 | 0 | 1 | 0 |
| empty_geom | 0 | 1 | 139 | 0 | 1 | 0 | 1 | 0 | 0 | 1 | 0 |
| parse_error | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |

Bold marks an exit code that hides a failure. S+hw png (not shown): 139,
except 1 for missing_include, missing_use and parse_error (they fail at parse
time, before rendering). S png is 139 (SIGSEGV) because it needs an X server
(§7); that column says nothing about S's exit-code logic.

Re-run: the fixtures and the runner script are in `fixtures/01/`
(`fx/`, `matrix.sh`; it writes `m1/matrix.tsv`, `m1/runs/*.std{out,err}`,
`m1/files/*`). The core of the script, per binary × spec × fixture × hw:

```sh
timeout 120 "$bin" ${hw:+--hardwarnings} $args "$fixture" > "$tag.stdout" 2> "$tag.stderr"; rc=$?
```

### Where the exit code is decided

- `main` loop: `rc |= cmdline(cmd)` per `-o`; a `HardWarningException`
  escaping evaluation sets `rc = 1`. `src/openscad.cc:1177,1180-1181@2021.01`;
  `src/openscad.cc:1183,1186-1187@9899c745`; `src/openscad.cc:1291,1294-1295@master`.
- `cmdline` returns 1 for: invalid suffix, output dir not a directory, input
  file not openable, parse failure. `src/openscad.cc:335-409@2021.01`;
  `src/openscad.cc:568-652@master`. Master also returns 1 when `-p` can't be
  read (`:662-664@master`, from #7329, master-only).
- `do_export`: `csg`/`ast`/`term`/`echo` always reach `return 0`
  (`src/openscad.cc:499-526,603-604@2021.01`; `:469-499,565@master`). Mesh and
  2D formats return 1 only via `checkAndExport` (wrong dimension or empty)
  (`:276-296,574-586@2021.01`; `:209-225,538-543@master`). PNG has no
  emptiness check (`dim` is 0 for PNG; `:538-561@master`).
- Evaluation errors never reach `rc`: `SourceFile::instantiate` catches every
  `EvaluationException` except `HardWarningException` and returns the root
  node as built so far. `src/core/SourceFile.cc:183-199@9899c745`
  (`catch (HardWarningException&) { throw; }` at :192, `catch
  (EvaluationException&)` at :194); same at `:184-200@master`. In 2021.01 the
  catch swallowed `HardWarningException` too: `src/FileModule.cc:193-200@2021.01`
  (fixed by #3743, `270f620f`, merged 2021-04-13 — **not** in 2021.01:
  `git merge-base --is-ancestor d1c445d4 openscad-2021.01` → false).

## Matrix B — streams

| What | Non-echo export (`-o x.stl`, `-o -` …) | Echo export (`-o x.echo` or `--export-format echo -o -`) |
| --- | --- | --- |
| ECHO / WARNING / ERROR / TRACE / DEPRECATED | stderr | the echo file / stdout |
| "Can't open input file", "Can't parse file", "Parser error" | stderr | the echo file / stdout |
| render statistics ("Geometries in cache…", "Top level object is…") | stderr | not produced |
| export data with `-o -` | stdout | stdout (the messages *are* the data) |
| `--help`, `--version`, unknown-option text | stderr | stderr |
| `--info` | stdout (`std::cout`, `src/openscad.cc:265@master`) | — |
| `--summary-file -` JSON (N only) | stdout, no trailing newline | not produced |

Mechanism: with no output handler, `PRINT_NOCACHE` writes `msg.str()` to
`std::cerr` (`src/printutils.cc:107-109@2021.01`;
`src/utils/printutils.cc:117-126@master`). Echo export installs `Echostream`
as the output handler before the input is read, so it captures every message
of that `cmdline` call (`src/openscad.cc:103-123,381-384@2021.01`;
`:138-166,604-607@master`). Echo file vs `--export-format echo -o -` stdout:
byte-identical for all 60 fixture×binary×hw pairs (`cmp` over `m1/`).

## 1. Exit codes — further detail

CLI-level failures (both S and N, `rc=1`): unknown option (prints
`unrecognised option '--bogus'` + usage to stderr; `help(..., true)` →
`exit(1)`, `src/openscad.cc:227-232@master`); missing input file; output
suffix unknown or absent; unknown `--export-format`; output directory missing;
`-o` without an input file.

```sh
openscad --bogus -o x.echo clean.scad          # rc=1
openscad -o x.echo nope.scad                   # rc=1, message goes INTO x.echo
openscad -o x.foo clean.scad                   # rc=1 "Invalid suffix foo. ..." (S: "Either add a valid suffix ...")
openscad --export-format foo -o - clean.scad   # rc=1
openscad -o nodir/x.echo clean.scad            # rc=1
```

Note the second line: with an echo output, even "Can't open input file" lands
in the echo file and stderr is empty.

Bugs in N that a runner will hit (fixed after N was built):

- Two `-o` with an echo export first segfault: `openscad -o a.echo -o a.csg clean.scad`
  → rc=139 on **both** S and N (only `a.echo` written). Fixed by `f4c369e8`
  (in RC1).
- Two `-o` with stdin input: the second output gets an empty program
  (`twoin.csg` 1 byte) on S and N, rc=0. Fixed by #7328 `e30261f4`
  (master-only).

## 2. Streams and messages

### Message groups and prefixes

`enum class message_group`: `src/printutils.h:30-32@2021.01`
(`Error, Warning, UI_Warning, Font_Warning, Export_Warning, Export_Error,
UI_Error, Parser_Error, Trace, Deprecated, None, Echo`);
`src/utils/printutils.h:57-71@master` (adds `HtmlLink`, renames `None`→`NONE`).
Prefix table `getGroupName`: `src/printutils.cc:171-200@2021.01`,
`src/utils/printutils.cc:182-200@master`:

| group | prefix printed |
| --- | --- |
| Echo | `ECHO: ` |
| Warning, UI_Warning | `WARNING: ` (there is no `UI-WARNING` prefix) |
| Error, UI_Error | `ERROR: ` |
| Font_Warning | `FONT-WARNING: ` |
| Export_Warning / Export_Error | `EXPORT-WARNING: ` / `EXPORT-ERROR: ` |
| Parser_Error | `PARSER-ERROR: ` — never emitted on the CLI path: parse errors use `Error` (`yyerror`, `src/core/parser.y:724@master`) and print `ERROR: Parser error: ...` |
| Trace | `TRACE: ` |
| Deprecated | `DEPRECATED: ` (deduplicated per text+location, `src/utils/printutils.h:259-264@master`) |
| None/NONE | no prefix (e.g. `Can't parse file '…'!`, render statistics) |
| HtmlLink (master) | no prefix; dropped on the CLI (`src/utils/printutils.cc:120@master`) |

Format: `<PREFIX>: <msg>[ <location>]` (`Message::str()`,
`src/printutils.h:53-57@2021.01`, `src/utils/printutils.h:91-98@master`).
Location is `in file <path>, line <n>` where `<path>` is relative to the
*document root* (`Location::toRelativeString`, `src/AST.cc:25-28@2021.01`,
`src/core/AST.cc:30-39@master`; master prints `on line <n>` when the location
has no file).

Observed specifics (both binaries unless noted):

- `ECHO` lines carry **no location**: `LOG(message_group::Echo, …)` with no
  `Location` (`src/core/control.cc:144@master`,
  `src/core/Expression.cc:714@master`; `src/control.cc:283@2021.01`).
- A failed assert:
  `ERROR: Assertion 'false' failed: "boom-module" in file assert_module.scad, line 1`
  then `TRACE: called by 'assert' …`, `TRACE: called by 'm' in file assert_module.scad, line 4`.
  N adds `TRACE: call of 'm()' …` lines (user-module parameters; switch off
  with `--trace-usermodule-parameters false`, N only).
- Deep recursion on N prints head and tail frames with
  `TRACE:   *** Excluding 7793 frames ***`; S prints only the first five.
- Paths differ by version. An assert inside a `use`d `../lib/chk.scad`:
  S `in file chk.scad, line 1`, N `in file ../lib/chk.scad, line 1`.
  Parser errors use an empty doc root, so their path is relative to the
  process **cwd**: `ERROR: Parser error: syntax error in file ../../.local/state/…/parse_error.scad, line 6`.
- Parse errors at EOF report a line past the end of the file (`line 6` for a
  4-line file) because `"\n\x03\n" + <-D text>` is appended before parsing
  (`src/openscad.cc:399@2021.01`, `:642@master`).
- Variable names in warnings are quoted `'x'` on S, `"x"` on N
  (`quoteVar`, `src/utils/printutils.cc:223-226@master`).
- Missing include: S `WARNING: Can't open include file 'x.scad'.` (no
  location); N `WARNING: Can't find include file 'x.scad'. in file <cwd-relative path>, line 1`
  (`src/core/lexer.l:444@9899c745`).
- "Can't parse file" on S and N is prefix-less and followed by an empty line
  (`LOG("Can't parse file '%1$s'!\n")`, `src/openscad.cc:622@9899c745`);
  master logs it as `ERROR:` without the blank line (`:650@master`, #7327).
- **Identical consecutive WARNING/ERROR/TRACE lines are capped at 5**
  (`src/printutils.cc:98-104@2021.01`, `src/utils/printutils.cc:108-116@master`).
  `for (i=[0:9]) echo(i=i, u=undefined_x);` → 5 WARNING lines, 10 ECHO lines
  on both.
- Message order is evaluation order, not source order: top-level assignments
  are evaluated before module instantiations, so a `WARNING: x was assigned on
  line 3 but was overwritten …` precedes a `DEPRECATED:` from line 1.

### Multi-line and quoted strings are not escaped

```sh
printf '%s\n' 'echo("line1\nline2");' 'echo("tab\there", "quote\"q");' > fmt.scad
openscad -o - --export-format echo fmt.scad | cat -A
# ECHO: "line1$
# line2"$
# ECHO: "tab^Ihere", "quote"q"$
```

Identical on S and N. A string value can therefore span lines, contain `"`,
and forge a line that starts with `ERROR:`. A line-oriented parser of ECHO
output is ambiguous; a runner that needs structured results must encode them
(area 02 owns how).

### Ordering between streams

Within one stream, order is emission order (`std::cerr` is unbuffered; the
echo stream is one `ostream`). Between stderr and stdout there is no ordering
guarantee to rely on; with echo export the question disappears because
everything is on one stream. The echo stream writes `"\n"`, not `std::endl`
(`src/openscad.cc:153@master`): on a crash (rc 139) buffered echo output can
be lost (**unverified** — not reproduced).

### `-q`

Only `Error`-group messages pass (`if (!OpenSCAD::quiet || msgObj.group ==
message_group::Error)`, `src/printutils.cc:107@2021.01`,
`src/utils/printutils.cc:118@master`). With `-q -o x.echo assert_module.scad`
the echo file contains only the `ERROR: Assertion …` line — no ECHO, no
TRACE — on both. S and N also hide prefix-less fatal messages under `-q`
("Can't open input file" → rc=1 with no output at all); master logs them as
`ERROR` (#7327 `f051005c`, master-only).

### Machine-readable output

None for messages, in any version. `--summary`/`--summary-file` (N only;
S: `unrecognised option '--summary'`, rc=1) write render statistics as JSON
(cache, camera, geometry, time) and contain no messages; not produced for echo
export. `--export-format param` (N only) writes the customizer parameter JSON.
No log-to-file option exists other than echo export
(`src/openscad.cc:945-1029@master` lists every option).

## 3. `--hardwarnings`

Semantics: `PRINT_NOCACHE` prints the message, then throws
`HardWarningException` if the group is `Warning` and no exception is in
flight (`src/printutils.cc:114-121@2021.01`,
`src/utils/printutils.cc:127-133@master`). So: **stops at the first
`Warning`-group message**, after printing it (and its TRACE lines); later
echoes/asserts don't run. It does not affect `Error` messages (asserts are
`Error`), and `UI_Warning`, `Font_Warning`, `Export_Warning`, `Deprecated`
do not stop.

Exit code:

- Warning during **parsing** (missing `use`/`include`): `parse()` catches the
  exception and calls `yyerror("stop on first warning")`
  (`src/parser.y:782@2021.01`, `src/core/parser.y:841-843@master`) →
  `ERROR: Parser error: stop on first warning …`, `Can't parse file`, rc=1 on
  S and N, all formats.
- Warning during **evaluation**: S swallows the exception in
  `FileModule::instantiateWithFileContext` (`src/FileModule.cc:198@2021.01`),
  so text formats exit **0** and mesh formats exit 1 only because the tree is
  empty. N rethrows (`src/core/SourceFile.cc:192@9899c745`) → `main` sets
  rc=1 for every format (matrix A, `warning` row).
- Warning emitted **inside a C++ catch block** (geometry-stage fallbacks):
  N (and RC1) test `!std::current_exception()`, which is non-null inside a
  catch block, so no throw → rc=0. Reproduced:
  `openscad --backend=manifold --hardwarnings -o mt.stl minkowski-cubes-touch-edge.scad`
  → `WARNING: CGAL error in CGAL_Nef_polyhedron3(): …`, rc=0. Fixed on master
  by #7347 (`40f83a65`, 2026-12-03: `std::uncaught_exceptions() == 0`,
  `src/utils/printutils.cc:127@master`) and #7345 (`9c89b2e4`,
  `EvaluationException` no longer derives from `std::runtime_error`, so
  `catch (std::exception&)` no longer swallows it). Both **master-only**
  (`git merge-base --is-ancestor 40f83a65 openscad-2026.11-RC1` → false).
  The fixture is `tests/data/scad/3D/misc/minkowski-cubes-touch-edge.scad@master`.

## 4. Run continuation after an error

Every evaluation error (assert, recursion, …) is an `EvaluationException`
that unwinds to `SourceFile::instantiate` (§1), so **the rest of the file is
not evaluated**. Observed on S and N:

| Where the assert is | Echo output stops after | Later `echo`/assert run? |
| --- | --- | --- |
| top level, before geometry | `ECHO: "start"` | no |
| top level, after geometry | `ECHO: "mid"` | no |
| inside module `m()` | `ECHO: "in-m"` | no (`in-m-after`, `after-m`, `end` absent) |
| inside function `f()` | `ECHO: "start"` | no |
| inside `for` loop | `ECHO: i = 1` (2nd iteration) | no |
| in a top-level assignment `x = assert(false) 1;` | nothing — not even `ECHO: "start"` on line 1, because assignments are evaluated before module instantiations | no |

Geometry kept after an error differs:

- S collects all top-level children, then attaches them, so any error leaves
  the root empty (`src/FileModule.cc:196-197@2021.01`,
  `src/localscope.cc:82-91@2021.01`) → mesh export rc=1.
- N appends each child as it is instantiated
  (`src/core/LocalScope.cc:82-92@9899c745`, `…@master`), so children
  instantiated before the error survive. `assert_module` exported as STL on N:
  24 facet vertices, all coordinates in {0,1} — exactly the first `cube(1)` —
  and rc=0.

Consequence: one process yields at most one assertion failure, and on N a
mesh export can "succeed" past it. Warnings (unknown variable/function/module)
do not stop evaluation unless `--hardwarnings`. Index out of range
(`[1,2][5]`) yields `undef` with **no** message on S or N.

## 5. Inputs

### `-D`

Each `-D` string is appended verbatim followed by `;\n` after the file text
and a `\x03` end-of-text marker (`src/openscad.cc:1087-1091,399@2021.01`;
`:1173-1178,642@master`). Consequences, all observed on S and N
(`d.scad` = `a = 1; echo(a=a, b=b, c=c, d=d, e=e, f=f); b = "file";`):

```sh
openscad -o - --export-format echo -D 'b=2' -D 'c="str"' -D 'd=[1,2,3]' -D 'e=undef' -D 'f=a+10' -D 'a=5' d.scad
# ECHO: a = 5, b = 2, c = "str", d = [1, 2, 3], e = undef, f = 15
```

- Values are OpenSCAD expressions: strings need inner quotes (`-D 'c="str"'`);
  `-D c=hello` means the variable `hello` (`WARNING: Ignoring unknown variable 'hello'`).
- A `-D` for a name the file assigns replaces that assignment's expression in
  place, silently (no "overwritten" warning: the `fileEnded` branch,
  `src/core/parser.y:773-774@master`); other assignments see the new value
  (`f = a+10` → 15).
- A `-D` for a new name adds a top-level assignment.
- `-D` is code injection: `-D 'b=1; echo("injected")'` runs the echo.
- A syntax error in `-D` is reported as a parse error of the **input file** at
  a line past its end, rc=1.
- Whether `-D` reaches variables of a `use`d file: **unverified** (by the
  scoping in §6 it should not).

### `-p` / `-P` (customizer parameter sets)

JSON: `{"fileFormatVersion": "1", "parameterSets": {"<name>": {"<var>": <value>}}}`.

| Case | S | N |
| --- | --- | --- |
| set applied | all top-level assignments, incl. non-literal (`e = 1+1`) and after a `module` definition | only customizer parameters (literal assignments before the first module) |
| string value `"7"` for a number | applied (n = 7) | applied |
| vector as string `"[3, 4, 5]"` (length ≠ default) | applied | ignored |
| vector as string of same length `"[6, 7]"` | applied | applied |
| vector as JSON array `[6, 7]` | ignored | ignored |
| `-D n=100` together with a set setting n | set wins (n = 7) | `-D` wins (n = 100) |
| set name not found | silent, defaults, rc=0 | silent, defaults, rc=0 (master warns, #7329) |
| `-p` file missing | `ERROR: Cannot open Parameter Set …`, defaults, **rc=0** | same text variant, **rc=0** (master: rc=1, #7329) |
| `-p` without `-P` | silently ignored | silently ignored (master warns) |

Source: `src/openscad.cc:412-417@2021.01`; `src/openscad.cc:654-681@master`.

### stdin, stdout

- Input `-` reads stdin, on S and N (`is_stdin = inputFiles[0] == "-"`,
  `src/openscad.cc:1172@2021.01`, `:1271@master`). Messages say
  `in file <stdin>`. Relative `use`/`include` resolve against the **cwd**
  (§6).
- `-o -` writes to stdout for every format tested (asciistl, binstl, off,
  3mf, csg, echo) on S and N; messages stay on stderr except for echo.
- `--animate` cannot go to stdout (`src/openscad.cc:1242-1248@master`).

### Other options

| Option | S (2021.01) | N |
| --- | --- | --- |
| `--export-format` | yes; ids `asciistl binstl stl off amf 3mf dxf svg nefdbg nef3 csg ast term echo png pdf` (`src/export.h:63-80@2021.01`) | yes; adds `param`, `wrl`, `pov`, … (`src/io/export.cc:88-108@master`); `stl` = `asciistl` on both |
| `-d deps` | yes; Make-style deps of the output: input + every `use`d/`include`d file, absolute paths | same output |
| `-m make_cmd` | yes | yes — runs `make_cmd '<file>'` for a missing dependency (`src/handle_dep.cc:39-44@master`); not exercised (**unverified** behaviour) |
| `--check-parameters false` | yes; suppresses `Too many unnamed arguments` / `variable b not specified` for user modules (S still warns for functions) | yes; suppresses both for modules and functions |
| `--check-parameter-ranges true` | yes; adds `WARNING: cube(size=-1, ...)`, `WARNING: sphere(r=-2)` (also under echo export) | same |
| `--trace-depth n` | absent (`unrecognised option`, rc=1) | accepted but **ignored**: N reads `vm["traceDepth"]` (`src/openscad.cc:1002-1004@9899c745`); 25 TRACE lines with or without `--trace-depth 3`. Fixed by #7189 (in RC1) |
| `--trace-usermodule-parameters` | absent | yes |
| `--summary`, `--summary-file`, `--backend`, `-O`, `--help-export`, `--animate-sharding` | absent | yes |
| `--enable` | absent (Debian build lacks `ENABLE_EXPERIMENTAL`; `unrecognised option`) | yes; features listed in `--help` |
| `-q`, `--hardwarnings`, `--debug`, `-D`, `-p`, `-P`, `--render`, `--preview` | yes | yes |

## 6. Library resolution

### `use` vs `include`, as observed (S and N identical)

`lib/mylib.scad`: `include <helper.scad>` / `echo("lib-top-level");` /
`libvar = 42;` / `function lf() = helper() + 1;` / `module lm() { cube(1); }` /
`cube(5);`

| | `use <../lib/mylib.scad>` | `include <../lib/mylib.scad>` |
| --- | --- | --- |
| functions, modules | visible (`lf = 11`, `lm()` renders) | visible |
| top-level variables | not visible (`WARNING: Ignoring unknown variable 'libvar'`, `undef`) | visible; a later assignment in the test file wins everywhere (`libvar = 7` after the include → `ECHO: libvar = 7`) |
| top-level `echo`, geometry | not run | run (`ECHO: "lib-top-level"`, `cube(5)` in the CSG) |
| the library's own `include`s | resolved relative to the library file | same |
| the used file's top-level assignments | evaluated **each time** a function from it is called: `sidevar = echo("used-file-assignment-evaluated") 3; function g() = sidevar*2;` — two calls print the echo twice | — |

### Search order

`find_valid_path`: absolute path → used as is; relative → first
`<dir of the including file>/<path>`, then `search_libs` over `librarypath`
(`src/core/parsersettings.cc:87-108,33-42@master`; same logic
`src/parsersettings.cc@2021.01`). `librarypath` is built once by
`parser_init()` (`src/parsersettings.cc:131-147@2021.01`,
`src/core/parsersettings.cc:154-177@master`):

1. each `OPENSCADPATH` entry, in order (`:` on POSIX; relative entries made
   absolute against the cwd; master: an empty entry means the cwd);
2. user library dir `$HOME/.local/share/OpenSCAD/libraries`
   (`PlatformUtils::userPath`, `src/platform/PlatformUtils.cc:116-138@master`,
   `documentsPath`, `src/platform/PlatformUtils-posix.cc:102-112@master`);
3. the build's `libraries` resource dir (N:
   `/opt/openscad/nightly/usr/share/openscad/libraries` contains `MCAD`; S:
   `/usr/share/openscad/libraries` does not exist).

Observed (S and N): sibling file beats `OPENSCADPATH`; `OPENSCADPATH=alt:lib`
picks `alt`, `lib:alt` picks `lib`; relative `OPENSCADPATH=lib` from cwd
`proj` works. `use <BOSL2/std.scad>` with `OPENSCADPATH` unset resolves
through `$HOME/.local/share/OpenSCAD/libraries` and fails with
`HOME=<empty dir>`. `use <MCAD/units.scad>` resolves on N only (bundled; MCAD
is unbundled on RC1/master by `e6a98623`).

How a test in `tests/` finds the library under test: a relative path from the
test file (`use <../src/lib.scad>`) works from any cwd; a bare name needs
`OPENSCADPATH` (or a sibling copy). With stdin input, the "including file's
directory" is the cwd: `use <../lib/mylib.scad>` from stdin resolved with cwd
`proj/tests` and failed with cwd two levels up. Missing library → `WARNING`,
rc=0 (fatal only under `--hardwarnings`).

## 7. Determinism, cost, environment

Byte stability (5 runs each, sha256; fixture with floats, rotate, sphere,
text):

| format | S | N |
| --- | --- | --- |
| echo | stable | stable (identical to S) |
| csg | stable | stable (differs from S) |
| term, ast | stable | stable (identical to S) |
| stl | **2 distinct hashes in 5 runs** | stable |

echo and csg hashes were unchanged under `LC_ALL=C`, `LC_ALL=de_DE.utf8`,
`LC_NUMERIC=de_DE.utf8`, `LANG=fr_FR.utf8`, and cwd `/`, on both. Message text
was not translated under `LC_ALL=de_DE.utf8`.

Startup (mean of 10 runs of `echo(1);`, `date +%s%N` around the loop):
S 24 ms, N 35 ms (`/opt/openscad/nightly/AppRun` direct: 33 ms) for echo, csg
and stl alike; `cube(1)` to STL: S 24 ms, N 36 ms.

Environment read (`getenv` in `src/`, excluding GUI/python, at master):
`OPENSCADPATH`, `HOME` (user library dir, font cache), `XDG_CONFIG_HOME`,
`XDG_DOCUMENTS_DIR`, `OPENSCAD_FONT_PATH`, `DISPLAY`,
`OPENSCAD_OFFSCREEN_CONTEXT`, `OPENSCAD_NO_PARALLEL`, `GUI_LAUNCHED`; 2021.01
also `OPENSCAD_DISABLE_GL20`. The cwd matters for: stdin includes, relative
`OPENSCADPATH` entries, the paths in parser-error messages, and relative `-o`
paths. `text()` output depends on installed fonts (**unverified** here beyond
the byte-stability run).

PNG with no display:

- N: works with or without `DISPLAY` (1948-byte PNG, rc=0); when mesa cannot
  write its shader cache it prints a warning to stderr.
- S: `Unable to open a connection to the X server.` /
  `Can't create OpenGL OffscreenView. Code: -1.` then SIGSEGV, rc=139, 0-byte
  file; same with `DISPLAY` unset. S needs a real X server (or Xvfb) for
  PNG; that was not available for these runs, so PNG on S was not observed
  working.

## 8. Other process-boundary facts

- A failed mesh export leaves an existing output file untouched
  (`echo STALE > x.stl; openscad -o x.stl echo_only.scad` → rc=1, file still
  `STALE`; S and N).
- `--debug=<module>|all` prints prefix-less debug lines through the same
  handler (`PRINTDEBUG`, `src/utils/printutils.cc:136-149@master`) — they
  would land in an echo export.
- `--help` and `--version` write to stderr (`LOG`), rc=0; `--info` writes to
  stdout.
- Running without `-o` starts the GUI when `DISPLAY` is set
  (`src/openscad.cc:194-206,1307-1317@master`); a runner must always pass `-o`.
- Geometry warnings (e.g. `Mixing 2D and 3D objects`, CGAL fallbacks) and
  `import()` of a missing file are not produced under echo export, because
  geometry is not evaluated there. A test that depends on them needs a mesh
  export (area 03).
- `openscad` on `PATH` may be a wrapper script rather than the binary. A
  runner should call a resolved binary path and record `--version`.

## Unverified / open

- Echo output lost on a crash because of buffering (§2) — not reproduced.
- `-m make_cmd` behaviour (§5) — not run.
- ~~Whether `-D` can override a variable inside a `use`d file~~: **it can.**
  Re-checked 2026-12-05. The library has `libvar = 1;
  function getlib() = libvar;` and the test does `use <lib.scad>` with
  `-D libvar=99`. `getlib()` echoes `99` on both S and N. Cause:
  `master:src/core/SourceFileCache.cc:108` appends `-D` to every parsed file
  (see 02 §8).
- PNG on S with a working X server or Xvfb: not run.
- Whether N reads GUI preferences (`$XDG_CONFIG_HOME/OpenSCAD`) in command-line
  mode, e.g. a default backend — not checked.
- S STL non-determinism: seen once (2 hashes in 5 runs) on a fixture with
  `sphere` and a 2D `text()` mixed into 3D; cause not investigated (area 03).
- Behaviour of RC1/master binaries: only read from source; no RC1 or master
  binary was run. The master-only fixes that change a runner's view are #7347,
  #7345 (`--hardwarnings` in catch blocks), #7327 (`-q` and prefix-less fatal
  errors), #7328 (stdin with several `-o`), #7329 (`-p`/`-P` errors, rc=1 on
  unreadable `-p`).
