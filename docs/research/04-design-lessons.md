# 04: Design lessons from earlier test tools

Question: what did earlier OpenSCAD test tools do, what did it cost them, and
where did they break? This file records ideas only. No code was copied, and every
idea below is in my own words. Each one is credited by name in §(a); §(c) says
which ones scadtest takes.

## Refs read

| Source | Ref |
| --- | --- |
| openscad/openscad | `da3cfdd2` (local partial clone) |
| BelfrySCAD/BOSL2 | `8158a705` |
| BelfrySCAD/openscad_test | `fa309c68` (v1.2.4) |
| BelfrySCAD/openscad_runner | `1c42e046` |
| BelfrySCAD/belfryscad | `5d248f9a` |
| nophead/NopSCADlib | `04338b06` |
| JustinSDK/dotSCAD | `bb33edfd` |
| davidson16807/relativity.scad | `3c57b82a` |
| HopefulLlama/UnitTestSCAD | `ad8ac537` |
| matths/SpecSCAD | `bdc6603e` |
| Machinome (formerly solid-node) | `a3e1be8f` |

- The solid-node docs URL (`solid-node.readthedocs.io/.../testing.html`) returned
  HTTP 404, so the Machinome repo docs were read instead.
- My repos were read at the HEADs given in §a.5.
- Behaviour probes ran on `openscad` 2026.10.03 (Manifold). The scripts are in
  `fixtures/04/` (`probe*.py`, `work/`, `try/`).
- `belfryscad` and `openscad-test` are not installed here, so their behaviour comes
  from reading the code only.

Paths are `repo:path:line` at the refs above.

---

## (a) Per source

### a.1 OpenSCAD's own harness

**Design**

- **CTest drives one Python driver.** `tests/test_cmdline_tool.py` runs a tool,
  writes `<file>-actual.<suffix>` under `build/tests/output/<test>/`, and compares
  it with `tests/regression/<test>/<file>-expected.<suffix>`
  (`test_cmdline_tool.py:59-79`).
  - The comparator is picked by suffix: `compare_png`, `compare_json`, or a
    unified text diff by default (`:171-273`).
  - There are 128 regression dirs (`ls tests/regression | wc -l`).
- **Regenerating goldens.** `TEST_GENERATE=1 ctest -R x` (or `-g`) writes the
  expected file directly (`:56`, `:303-309`). `doc/testing.md` step 7 then says
  "Manually verify that the output is correct". Review is a human step with no
  tooling.
- **Variants share goldens.** `EXPECTEDDIR` lets several variants share one golden
  (`tests/cmake/TestFunctions.cmake:398-400`).
  - The CGAL and Manifold render tests share `render/` except for files listed in
    `RENDER_DIFFERENT_EXPECTATIONS`, each with a comment saying why
    (`tests/CMakeLists.txt:608-629`, `:867-875`).
- **Tests are grouped into configurations.**
  - `Default`, `Heavy` (">5 s on a 2023 desktop"), `Examples`, `Bugs` and `All`
    (`CMakeLists.txt:738-760`; `doc/testing.md` "Valid configs").
  - `EXPERIMENTAL` tests are added only when the build is experimental
    (`TestFunctions.cmake:436-490`).
- **Expected failure is checked by exit code only.** `add_failing_test` plus
  `shouldfail.py` compares the exit code with `--retval` and nothing else
  (`shouldfail.py:72-73`). There are 10 uses (`CMakeLists.txt:843-1133`).
  - A specific error message is pinned another way: an echo golden that contains
    the `ERROR:`/`TRACE:` lines. For example,
    `tests/regression/echo/assert-fail1-test-expected.echo` is exactly the ERROR
    line plus the TRACE line.
- **Nondeterminism is handled by targeted normalisation**, not a global
  canonicaliser:
  - strip `, timestamp = N` (`test_cmdline_tool.py:116`);
  - scrub 3MF UUIDs, the creation date and namespace attributes (`:280-298`);
  - drop lines matching a per-test or global regex (`OPENSCAD_TEST_EXCLUDE_LINE`,
    e.g. `TRACE: *** Excluding N frames ***`, `CMakeLists.txt:197-213`);
  - pin fonts with `OPENSCAD_FONT_PATH` (`:340-343`);
  - give 2D tests a fixed top-down camera (`TestFunctions.cmake:443-449`).
  - Float rounding in the normaliser was removed once OpenSCAD's own number
    printing became deterministic; the old code is left commented out
    (`test_cmdline_tool.py:118-127`).
- **PNG comparison** (`image_compare.py:8-84`):
  - per-pixel differences below 8 are zeroed;
  - a 3×3 block fails only if all 9 pixels differ in the same direction;
  - a red mask image of the failing pixels is written next to the actual file.

**Strengths**

- Every output kind gets a golden: echo, AST, CSG, term, every export format and
  PNG.
- Lists that legitimately differ are explicit and carry a reason.
- Slow tests and known-bug tests are opt-in configurations.
- The comparison is fuzzy only where rasterising forces it (PNG).

**Weaknesses (evidence)**

- **The maintainer says not to copy it.** "It's very much not recommended to copy
  any of the scripts" (Marius Kintel, list thread "Automated Testing",
  2025-10-10).
  - Its size: the original 2010 driver was 140 lines over 2 files
    (`git show --stat 9642787a`). Today it is 489 + 98 Python lines,
    1575 CMakeLists lines and 679 lines of cmake helpers (`wc -l`), and the driver
    has 111 commits (`git log --oneline -- tests/test_cmdline_tool.py | wc -l`).
- **Mesh goldens are fragile, so OpenSCAD compares images instead.** Kintel: "exact
  vertex coordinates and tessellation is hard to guarantee … This is why we compare
  images." He suggests `--enable=predictible-output` (same thread, page 2).
- **Goldens churn with OpenSCAD itself.**
  - 72 of 581 commits in the year to 2026-12-04 touched `tests/regression`
    (`git log --since=2025-12-01`).
  - Many of them only reworded messages or changed number precision:
    - `0bb449e5` reworded a warning: 5 golden files;
    - `edbc49b3` full precision in OBJ: 4 files, 311+/290−;
    - `ec3a2e3f` OFF/WRL precision: 2 files.
  - A user's echo or mesh golden would break on the same upgrades.
- **Goldens are written without a check.** In generate mode the expected file is
  opened and overwritten before the tool runs (`:303-319`). A run that fails
  (`returncode != 0`, `:356-358`) still leaves a truncated or wrong golden behind.
- **`shouldfail.py` checks the exit code only**, so an expected failure passes on any
  error with that code.
- **The harness does not test itself.** The one self-test, "alphafail" (a golden
  that must fail to compare), is commented out; `TEST_GENERATE` also defeats it
  (`CMakeLists.txt:1136-1143`).
- **`compare_json` has a dead error path.** `except err:` names an undefined
  variable (`test_cmdline_tool.py:191`), so a malformed JSON file raises a
  `NameError` instead of reporting.
- **A comparator always passes.** `compare_png` with `image_compare` returns True
  whenever the comparator exits 0 (`:265-266`). Correctness depends on the external
  script's exit-code contract alone.

**Ideas worth taking**

- Name each golden by test and variant, kept next to the test sources, and write
  the actual output beside it for diffing.
- Allow a variant to share another's golden, and list every deviation with a
  reason.
- Normalise per format and declare it: strip known-unstable fields and give
  per-test line-exclusion patterns. Never round silently.
- Make slow and known-bug groups opt-in.
- Image comparison that ignores scattered noise but fails on coherent change, and
  writes a mask showing where.
- Pin an expected error by matching the message text, not only the exit code.

### a.2 BOSL2 tests

**Design**

- **One `.scadtest` TOML file per library file, one `[[test]]` per function.**
  54 files, 1034 entries (`TESTING.md:3,32`; grep count).
  - Each entry is an inline script that wraps its asserts in `module test_<fn>()`.
- **Assertion helpers** `assert_equal` and `assert_approx` (`utility.scad:960`,
  `:993`) echo EXPECT / GOT / DELTA / INFO blocks, then call `assert`.
  - `approx()` recurses into nested lists with an absolute eps, default 1e-9
    (`comparisons.scad:38-50`, `math.scad:35`).
- **Pass rule:** no error, **no ECHO** and no WARNING (`TESTING.md:66-72`).
- **Coverage:** `scripts/func_coverage.py` counts a function as covered if any test
  is named `test_<fn>`. CI fails below 99% by grepping the "Total coverage:" line
  (`.github/workflows/main.yml:48-64`).
- **Runner:** `scripts/run_tests.sh:20-25` prefers `belfryscad --test` and falls
  back to `openscad-test`. CI installs only belfryscad (`main.yml:33-39`).

**Strengths**

- Readable failure reports (EXPECT/GOT/DELTA).
- Recursive tolerance over nested lists.
- A coverage gate exists at all.
- Expected-failure entries exist (64 of them).

**Weaknesses (evidence)**

- **A stray tolerance argument is silently taken as info.** `assert_approx` has no
  eps parameter; its third positional argument is `info`.
  - `test_math.scadtest:985` and `test_nurbs.scadtest:710` pass `1e-10` and `1e-9`
    there, and those become info text.
  - Tests that need a looser tolerance use bare `assert(approx(…, eps=))`, which
    prints no diagnostics (`test_color.scadtest:75-85`).
- **The failure points at the helper, not the test.** OpenSCAD reports the ERROR at
  `utility.scad` line 972. The test's line appears only in a TRACE line, and it is
  relative to a temp copy (verified by running it).
- **The first failing assert hides the rest of the test** (verified).
- **Geometry is never checked.**
  - `shape_compare()` produces geometry but asserts nothing, and tests run with
    `generate=False` (`utility.scad:1028`; `test_shapes3d.scadtest:114-145`).
  - BOSL2#335: "we have no mechanism for checking validity of geometry outputs".
- **Coverage matches names only.**
  - Column-0 `function ` definitions only; the 466 modules are invisible to it.
  - `_` names are exempt.
  - `tests/test_foo.scadtest:1-12` is a stub that exists only to satisfy the gate.
  - A duplicate definition (`helix` at `drawing.scad:1298`/`:1498`) only warns.
- **Reordered but equivalent output fails.** On s390x a region's parts came out in
  another order, and the fix needed a domain comparator, `are_regions_equal`
  (BOSL2#1623).
- **CI never runs real OpenSCAD**, only belfryscad's evaluator (`main.yml:20-39`).

**Ideas worth taking**

- An expected / actual / delta report.
- Recursive approximate comparison with the tolerance as a named parameter that
  cannot be confused with a message.
- A coverage gate based on what actually executed, not on names.
- Domain equivalence comparators (orders and windings that should compare equal).
- Fixed random seeds (#335).

### a.3 openscad_test (`openscad-test`) and belfryscad `--test`

**Design**

- **TOML `[[test]]` keys:** `name`, `script` | `script_file`, `set_vars`,
  `expect_success`, `assert_[no_]echoes`, `assert_[no_]warnings`, `timeout` (60 s).
  A `[config]` table sets defaults (`parser.py:61-97`).
- **Pass/fail:**
  - The run must exit 0 **and** have no stderr line starting `ERROR:`/`TRACE:`
    (`openscad_runner/__init__.py:279-283`).
  - Then echo and warning substrings are checked (`runner.py:84-123`).
- **Expected failure:** `expect_success=false` passes on any error
  (`runner.py:90-92`). There is no key to match the error text.
- **Execution:**
  - openscad-test runs one process per test, `-j 5` within a file, files in
    sequence (`main.py:60-90`).
  - belfryscad evaluates in-process with its own C++ evaluator and no geometry
    (`scadtest.py:149-153`).
- **Coverage (belfryscad only):** statement, branch and body coverage of library
  files, merged across tests, with `/* nocov */` exclusions, a `--coverage-min`
  gate and JSON output (`scadtest.py:220-299`; `coverage.py:112,192`).

**Strengths**

- Small and declarative, with strict defaults.
- It scans the output instead of trusting the exit code. This is necessary: a
  runtime assert exits 0 (verified).
- belfryscad converts `set_vars` to correct OpenSCAD literals
  (`scadtest.py:100-130`) and turns an evaluator crash into a failed test.

**Weaknesses (evidence)**

- **The timeout kills nothing.** `future.result(timeout=)` sits inside a
  `with ThreadPoolExecutor`, whose exit waits for the work
  (`runner.py:70-79`; belfryscad `scadtest.py:155-161`).
  - Reproduced: a 1 s timeout on a 3 s job returned after 3.0 s.
  - A hung OpenSCAD hangs the whole run.
- **openscad-test passes `set_vars` unquoted** (`-D name=value` with Python's
  `str()`, `__init__.py:248-249`).
  - Verified: `-D w=True` and `-D w=hello` both give `WARNING: Ignoring unknown
    variable` and `undef`.
- **Unknown keys are ignored**, so a typo such as `expect_sucess` does nothing
  (`parser.py:67-97`).
- **Duplicate test names are not detected.**
- **One malformed file aborts the whole run** (`main.py:76-80`).
- **Echo matching is line-based.** A multi-line echo loses its later lines,
  because only lines that start `ECHO:` are kept (verified that the second line of
  `echo("a\nb")` has no prefix).
- **Failure lines point into a temp file**, not the `.scadtest` line.
- **belfryscad is a second oracle.** Its evaluator strips the `ECHO:` prefix and
  the quotes (`docsgen/runner.py:175-176`), so the README idiom
  `assert_echoes=["ECHO: 42"]` would likely not match. **Unverified**: not run.
- **No geometry, no parametrization, no golden files.**

**Ideas worth taking**

- A declarative manifest with file-level defaults.
- Strict "no stray echo or warning" by default.
- Judge by the exit code **and** a scan of the output.
- A real kill on timeout.
- Typed value-to-literal conversion for injected variables.
- Reject unknown keys and duplicate names.
- Execution-based coverage with exemption markers and a threshold
  (belfryscad).

### a.4 NopSCADlib, dotSCAD, relativity.scad, UnitTestSCAD, SpecSCAD, Machinome

**NopSCADlib**

- **Design:**
  - Renders every `tests/*.scad` to a PNG with a fixed camera and colour scheme,
    plus a BOM JSON (`scripts/tests.py:39,247-253`).
  - When more than 20 pixels differ (`magick compare -fuzz 5%`) it **overwrites the
    committed PNG** and writes `<name>_diff.png`. Review happens in `git diff`
    (`tests.py:40-41,57-84`; `docs/usage.md:106-107`).
  - `c14n_stl.py`:
    - rotates each facet so its lowest vertex comes first, keeping the winding;
    - sorts the facets and folds `-0` to `0`;
    - keeps the number text as OpenSCAD printed it (`:23-84`).
  - `times.py` keeps per-file wall time and prints the change in colour
    (±0.3 s), never as a gate (`:55-80`).
  - Rebuilds are skipped using `-d` depfiles, mtimes and `options.json`
    (`deps.py:42-52`).
- **Breaks:**
  - **Nothing fails on a change**: images are blessed automatically.
  - **A broken comparator blesses too**: non-numeric output becomes -1, which
    counts as "changed" and overwrites (`tests.py:67-77`).
  - Rebuilds are keyed by mtime.
  - c14n does no rounding and assumes OpenSCAD's ASCII header (`:74`).
  - There is no CI.
- **Take:** facet canonicalisation, made stricter with explicit rounding; a
  two-knob image comparison (per-pixel fuzz, count of pixels allowed to differ)
  with a saved diff image, defaulting to *fail plus a candidate file*; wall-time
  history; a content-hash cache keyed on the depfile.

**dotSCAD**

- **Design:**
  - `src/unittest.scad` has three assertion *modules* (`assertEqualPoint`,
    `assertEqualPoints`, `assertEqualNum`). Each checks length first, uses an
    absolute epsilon of 1e-4 by default (settable per call), compares vectors by
    norm, and reports "expected: X, but: Y" (`:1-35`).
  - **Test hooks:** library modules call an empty `test_<module>()`. A test file
    redefines it with assertions, which lets a test see a module's internal
    values (`src/rounded_square.scad:28-34`,
    `test/test_rounded_square.scad:4-11`).
- **Breaks:**
  - Stops at the first assert.
  - **A hook that is never called passes vacuously.**
  - `test_all.scad` includes everything into one namespace, so hooks leak between
    files.
  - No runner and no CI; the last test commit was 2022.
- **Take:** a tolerance on every numeric assert; vector-norm comparison; observing
  module internals through hooks, paired with a "hook ran N times" count.

**relativity.scad**

- **Design:** `echo` of `[label, expr == expected]`, or `_unit_test(name, [a1,e1,a2,e2…])`
  printing `name: passed` or every pair (`strings.scad:918-934`).
- **Breaks:**
  - No exit code: a person scans the output for `false`.
  - The flat alternating list runs one pair past its end
    (`strings.scad:919-923`); it is harmless only because `undef==undef`.
  - `peg.test.scad:1` includes a file deleted in `68e992b`, and nothing noticed.
  - Exact `==` only.
- **Take:** a one-line verdict per group with detail only on failure; treat a test
  file that fails to load as a failure.

**UnitTestSCAD**

- **Design:**
  - A Node library. A function probe wraps the expression in marker echoes plus a
    dummy `cube(1)` and slices the text between the markers
    (`src/file/FunctionFile.js:6-38`).
  - A 3D probe regex-parses ASCII STL for the bbox (`src/api/ThreeDModule.js:29`).
  - A 2D probe parses SVG (`TwoDModule.js`).
  - v3 dropped its own assertions: "Let better projects do the test running"
    (issue #56).
- **Breaks:**
  - The vertex regex has no minus sign and no exponent, so negative coordinates
    are dropped silently (`ThreeDModule.js:29`, although #51 is closed).
  - SVG decimals are mangled (`TwoDModule.js:9,56,62`).
  - Fixed temp names in the cwd collide in parallel runs (`File.js:5`).
  - The README example cannot run (`Header.js:7-8`).
- **Why it stalled:** CI was added on the last commit day (2019-04-04) and never
  reported; Greenkeeper failed (#57); the toolchain was node 10; only README PRs
  came after.
- **Take:** a marker-delimited value channel carrying a machine-readable payload; a
  real parser for STL and SVG; a temp dir per test. Lesson: a host-language harness
  without CI from day one rots.

**SpecSCAD**

- **Design:**
  - `expect`/`it`/`describe` built from OpenSCAD function literals. Results are
    collected as strings, so every test runs instead of the first assert
    aborting (`specscad/test.scad:14-35`; README:40,56).
  - Comparators are a parameter: `num_equal` (1e-6), `chop`, `list_equal(fn)`
    (`equality.scad`).
- **Breaks:**
  - Pass and fail are counted by counting ✔/✘ glyphs in the output string
    (`test.scad:26-27`).
  - `run_tests.sh` keeps only the text between the first and last `"`, so
    WARNING/ERROR lines are dropped, and it **always exits 0** (`:35-51`).
  - `chop` floors, so values just either side of a boundary compare unequal.
  - `actual` is evaluated eagerly, so an assert inside the code under test still
    aborts the file.
- **Take:** collect results as data inside OpenSCAD and emit them once; a
  comparator as a parameter; one process per file so a crash costs one file.

**Machinome (solid-node)**

Python and B-rep; adjacent to scadtest rather than OpenSCAD-native.

- **Design** (`packages/machinome/docs/reference/assertions.rst`):
  - Assertions on pairs: not intersecting, intersecting, overlap volume above or
    below a bound, inside, close, far.
  - **Two-sided fit checks:** `assertBlockedBeyond` together with
    `assertFreeWithin`, because blocking alone passes for an undersized bore that
    always rubs (`:72-93`).
  - `assertNoSolidInterference` deliberately takes no epsilon: "a volume waiver
    can hide a real narrow penetration" (`:113-129`).
  - Tests run over animation instants. A failure reports its first failing
    instant, in a form that can be pasted back to rerun it alone (`:193-203`).
  - **An unexpected success fails the run** (`:216-222`).
  - Two engines: fast mesh for development, exact for CI, with the verdict checked
    to agree (`docs/howto/fast-tests.rst:15-37`).
  - A verdict cache keyed by content hash plus a framework, kernel and platform
    stamp (`_verdict_store.py:5-40`).
- **Breaks:**
  - Vertex-only checks depend on mesh density (`assertions.rst:63-66`).
  - It needs a heavy stack (OCCT, manifold3d).
- **Take:** two-sided fit checks; parametrizing over `$t` with a rerunnable failing
  case; a strict expected failure; failures that name the part path; a cache keyed
  by content and tool version.

### a.5 My repos

Read at: battpack `4f543a2`, DraftSCAD `0304860`, iLOX `f8a0379`, tube-bender
`ae21135`, lindenmayer `54ee109`, tessella `c9a4007`, linkmail `6ca79b3`.

Measured on 2026.10.03; these facts drive several rows below:

| Fact | Evidence |
| --- | --- |
| A failed render leaves the previous output file in place, with rc 1 | probe wrote "STALE" before the run; it was still there after |
| `-D nosuch=1` is ignored silently, with rc 0 and empty stderr | probe |
| Identical messages are capped at 5 | 9 straddling extrudes gave 5 ERROR lines |
| CSG export reports no evaluation-time geometry error (`rotate_extrude` across the axis) | probe |
| An empty or face-touching intersection exits 1 with `Current top level object is empty.` and **no** WARNING/ERROR prefix | probe |
| Union-find on shared vertices merges cubes touching at a face, an edge or a vertex into 1 piece | `probe3.py` |
| The default `-o x.stl` is ASCII (`solid OpenSCAD_Model`) | probe; `src/io/export_stl.cc:264` |
| The binary header is `"OpenSCAD Model\n"` | `export_stl.cc:235` |

**battpack** (Python runner plus `probe.scad`, `-D` matrix)

- **Design:**
  - `CONFIGS`×`DEFAULTS` (`tests/test_battpack.py:38-50`), with sizes re-derived
    in Python.
  - The probe selects an intersection and moves it (`probe.scad:23-50`).
  - `touches` means volume > 0.001 mm³ (`:113-119`).
  - Fit is bracketed: clear at rest, contact when nudged (`:135-166`).
  - The refusal check needs rc ≠ 0 plus a named message (`:198-199`).
  - A global `NOISY` list collects warnings (`:53,62,204`).
- **Breaks:**
  - The probe cannot tell touching from clear (comment at `:111-112`;
    `00-prior-art.md` §5).
  - The grid and box checks ignore rc and reuse `case.stl`, so a failed render
    reads the previous STL (`:128-133`, `:178-183`).
  - Binary STL only; exact-float union-find; no timeout; hand-quoted `-D`
    strings.
- **Take:** the nudge bracket; a global diagnostics collector; named configs.

**DraftSCAD** (`// expect:` / `// reject:` fixtures)

- **Design:**
  - Each fixture is exported to CSG with stderr merged (`tests/run.sh:21`).
  - It fails on rc ≠ 0 or `^(WARNING|ERROR)` (`:22`).
  - The regex comments must or must not match (`:26-32`).
- **Breaks:**
  - **A malformed `reject` regex passes.** `! grep -Eq` turns grep's exit 2 into
    success (`run.sh:31`). Verified with this shell's grep: pattern `a(` gave
    `rc=2` and `problems=0`.
  - A fixture with only `reject` lines passes when nothing is drawn.
  - Matches depend on OpenSCAD's number formatting.
  - CSG export misses geometry errors (table above).
  - `DEPRECATED` is not scanned.
- **Take:** expectations written inline in the fixture, with pattern errors made
  fatal and numbers compared numerically.

**iLOX** (`tests/run.sh`)

- **Design:**
  - The rejection cases count themselves: `-D case=-1` trips a range assert that
    names the last index (`:25-26`).
  - Argument rejections match the expected message (`:61-70`).
  - A threshold bracket: shift 0.19 must be empty, 0.21 must render (`:39-49`).
  - CSV ladder columns are checked against top-level parameters, because OpenSCAD
    ignores unknown `-D` names (`:77-85`).
- **Breaks:**
  - `rejected_inputs` accepts *any* `ERROR:`-prefixed assert, not the one each
    case targets (`:31`, read).
  - The column guard is the regex `^$col = ` (`:81`), so it misses `col=1`
    written without spaces.
  - The number sniff accepts `1.2.3` (`:90`).
- **Take:** per-case expected messages; brackets; validating `-D` names.

**tube-bender** (justfile)

- **Design:**
  - `check-sizes` reads the registry from echo output.
  - An `expected` list of known failures **fails both ways**: an unlisted failure,
    or a listed one that now builds (`justfile:125-155`, read).
  - `check-scad`: a non-entry file must emit no geometry (`:38-62`).
- **Breaks:**
  - It scans only `^ERROR`, with no `--hardwarnings`, so an unknown module passes.
  - A known failure is keyed by name only, so a listed size that starts failing
    for a different reason stays "known".
  - `undef|nan|inf` is matched case-insensitively on words (`:180`), so "info"
    matches.
- **Take:** strict expected failures that also pin their reason; a "library emits
  nothing" check.

**lindenmayer** (fingerprints)

- **Design:**
  - `CHECK name value` echoes are compared as exact strings
    (`tests/test_lsystem.py:29-49,103-105`).
  - Per-grammar checksums over `round(x*1e6)` (`:51-74`).
  - `--update` rewrites `fingerprints.txt`.
  - The refusal check needs the *first* diagnostic to be the assertion
    (`:139-140`).
- **Breaks:**
  - **`--update` writes even when the same run reported warnings or missing rows.**
    The write at `:116-118` does not depend on the check at `:114-115` (read).
  - A checksum says *that* something changed, not what.
- **Take:** the update flag, but refusing a dirty run; the "first diagnostic"
  refusal rule.

**tessella / linkmail** (assert files)

- **Design:**
  - Assert files exported as echo, failing on `^(WARNING|ERROR)`
    (`tessella/justfile:11`).
  - linkmail adds an `all checks passed` sentinel (`tests/test_linkmail.scad:52`;
    `justfile:6`).
- **Breaks:**
  - One failure per run.
  - tessella echoes counts it never compares (`tilings.scad:41-45`).
  - linkmail discards stderr, and its refusal check is a bare grep
    (`justfile:6,9`).
- **Take:** a sentinel or count proving the file ran to the end.

**P, a library port of mine** (not public; lessons only)

- **Design:** three comparison tiers: normalised CSG, a canonical STL hash, and
  measured volume, bounds and watertightness. Goldens pinned to one OpenSCAD
  version and enforced by a test, with the nightly as an advisory lane. Known
  render messages are tolerated per case with an exact count. Guards against an
  empty CSG and against cases silently disappearing from the corpus. The gates
  were mutation-tested.
- **Breaks:** one render helper trusts the exit status plus `--hardwarnings` and
  reads no output; two helpers in the same repo diverge. Goldens differ by about
  2e-6 relative between CGAL and Manifold. Two of its openscad-test tests could
  not fail.
- **Take:** version-stamped goldens; tolerated diagnostics per case with a count;
  an empty-output guard; a guard against cases silently disappearing; a reference
  lane plus an advisory lane; bounds, not just size.

**My OpenSCAD repo conventions**

- A render-only test proves little.
- Read the output, not the exit status. The conventions miss that CSG export
  never reports geometry errors.
- **Break each check once and watch it fail.**
- Echo checks compare to 1e-5.
- OpenSCAD is pinned by sha256 in CI.

**Python helpers, compared across 34 runners** (survey script, read)

| Helper | What the copies do | Defects found |
| --- | --- | --- |
| STL parse | 33 binary only, 1 ASCII only (ergonomic-handle); none sniffs the format | the binary parser raises `struct.error` on ASCII |
| Volume | signed tetrahedron sum (14 repos) | — |
| Piece count | union-find on exact float vertices (30 repos) | joins at an edge or vertex count as one piece |
| `-D` strings | hand-quoted `'"AA"'` in most; `json.dumps` in christmas-ornament and levernut | — |
| Warning scan | `startswith` in most; substring `"ERROR" in stderr` in tiny-house and christmas-ornament; DEPRECATED only in P | — |
| "Empty" detection | exact message in some; **any `"empty"` substring** in snapfit `:56`, infinity-cube `:84`, geodesic-dome `:144`, junctionbox `:59`, enclosure `:63` | an ECHO containing "empty" reads as no geometry |
| Order of checks | bayonet-lock `overlap()` returns 0.0 on "empty" **before** checking rc or errors (`tests/test_bayonet.py:87-90`, read) | a failed assert reads as "clear"; battpack, load-cell, infinity-cube and voronoi share the order but a global collector closes the hole |
| Stale output | only voronoi and tiny-house delete the target first | the others can read the previous file |
| Timeout | none in 34 of 34 | — |
| Temp dir | `TemporaryDirectory` mostly | bayonet-lock uses `mkdtemp` and never removes it (`:81`) |
| Exit code | bayonet-lock overwrites `returncode` (`:55-56`) | the real exit code is lost from the report |

---

## (b) Recurring needs × who handles them how

Key: **—** = not handled. "Mine" = my 48 repos (§a.5).

| Need | OpenSCAD suite | BOSL2 / openscad-test | NopSCADlib | SpecSCAD / dotSCAD | Machinome | Mine |
| --- | --- | --- | --- | --- | --- | --- |
| Make up for the exit code | its own driver plus goldens that hold ERROR | rc **and** `^ERROR/TRACE` scan | `--hardwarnings` plus a log scan | — (always exit 0) / none | n/a | ~40 copies; regexes differ; DEPRECATED in 1 |
| Assert a value | echo golden | `assert_equal`/`assert_approx`, stops at the first | — | collected results / stops at the first | Python | asserts, or echo parsed in Python |
| Float tolerance | exact text after normalisation | absolute 1e-9, recursive; eps not settable on `assert_approx` | — | 1e-6 abs, floor `chop` / 1e-4, vector norm | none, by design, for interference | 0.01 on sizes (~28); exact strings for echo (lindenmayer, bayonet) despite the 1e-5 rule |
| Expected rejection | exit code only, or an echo golden holding the ERROR text | any error | — | — | — | message regex (iLOX, battpack, lindenmayer "first diagnostic") |
| Expected failure (xfail) | `Bugs` configuration, opt-in; XPASS not detected | — | — | — | strict, XPASS fails | tube-bender: fails both ways, by name |
| Parametrization | one test per file × flags | none (loops inside the script) | env `-D` options | — | over `$t` instants | `-D` matrices, ladders from CSV, registry sweeps |
| Inject values | `-D`, `-p/-P` | `set_vars` (unquoted bug; belfryscad typed) | `-D` | — | Python | hand-quoted or `json.dumps`; iLOX validates names |
| Goldens and update | `TEST_GENERATE`, review by hand | — | auto-overwrite plus a diff PNG | — | — | `--update` (3 repos), `just goldens` (P) |
| Mesh canonical form | exact text; images preferred | — | facet sort, `-0` folding | — | — | canonical hash (P) |
| Nondeterminism | targeted scrubs, line excludes, pinned fonts | fixed seeds (proposed) | fuzzy PNG | — | content-keyed cache | rounding before hash (lindenmayer) |
| Volume / pieces / bbox | — | — | bounds in `bounds.json` | — | exact B-rep | 14 / 30 / ~28 repos, copied |
| Fit / interference | — | — | — | — | two-sided fit, no epsilon | probe.scad in 13 repos; brackets in battpack and iLOX; touching ≠ clear unresolved |
| Kernel or version split | `EXPECTEDDIR` plus a listed deviation set | — | — | — | engine verdict-agreement check | P pin plus an advisory lane |
| Coverage | — | names (BOSL2), executed (belfryscad) | — | — | — | — |
| Timing | Heavy configuration | timeout (does not kill) | time history | — | measured engines | none |
| Failure location | file of the golden plus a diff | helper line, temp-file line | — | `it` text / assert line | part path plus instant | Python message |
| Self-test of the harness | commented out | — | — | — | — | the "break it once" rule; mutation tool (a private parts repo) |

---

## (c) Principles and anti-patterns

Each principle says which evidence motivates it.

**Principles**

1. **Diagnostics decide the result, not the exit code alone.**
   - The verdict combines the raw exit code, classified diagnostics and whether
     the output exists. Errors always beat "empty".
   - Evidence: rc 0 on a runtime assert (openscad-test, verified); bayonet-lock's
     "empty before error" bug; CSG export missing geometry errors.
2. **Clear the output before every run.**
   - Evidence: a failed render keeps the stale file (probe); battpack `:128` and
     bayonet-lock `:177` read the previous file.
3. **Match OpenSCAD's diagnostics as whole lines with known prefixes.** Never
   match bare words.
   - Evidence: the five `"empty"` substring matches; tube-bender's "info"/`inf`;
     openscad-test dropping later echo lines.
4. **An expected failure names its reason, and fails both ways.**
   - Evidence: `expect_success=false` and `shouldfail.py` pass on any error;
     iLOX `:31`; tube-bender keys by name only; pytest `xfail(strict=True,
     raises=…)` (docs.pytest.org "skipping"); Machinome's XPASS failure.
   - Match the *user's own* assert message, not OpenSCAD's wording, which churns:
     `0bb449e5` reworded a warning across 5 goldens.
5. **Tolerance is explicit, named and sensible by default.**
   - Absolute and relative tolerances, recursive over lists, and a stray
     positional number is rejected.
   - Evidence: BOSL2 `test_math:985` and `test_nurbs:710`; Catch2 recommends
     `WithinRel || WithinAbs` and deprecates asymmetric `Approx`; pytest.approx
     uses rel 1e-6 / abs 1e-12 with an opt-in `nan_ok`.
6. **Report every failure, not just the first.** Collect results as data and
   emit them through one marker-delimited, machine-readable channel; count them in
   the host.
   - Evidence: BOSL2, dotSCAD and tessella stop at the first assert; SpecSCAD
     collects results but counts glyphs; UnitTestSCAD's marker-delimited echo.
   - A crash should cost one file, not the run.
7. **Prove the test ran.** A file or hook that records zero assertions fails, and
   so does one that fails to load or lost cases.
   - Evidence: dotSCAD's vacuous hooks; relativity's dead `peg.test`; linkmail's
     sentinel; P's `RETIRED` guard; DraftSCAD's reject-only fixture
     passing on empty output.
8. **Goldens are written only on explicit request, only from a clean run, and with
   a diff shown.**
   - Without the update flag a missing golden fails in CI and writes a candidate
     file locally. Unreferenced goldens are reported.
   - Evidence: OpenSCAD writes the golden before the tool runs; lindenmayer
     updates from a dirty run; NopSCADlib blesses automatically; Jest `--ci`
     never writes a new snapshot; insta `INSTA_UPDATE=auto` is `no` on CI, `new`
     (a `.snap.new` candidate) elsewhere, and `--unreferenced=reject`
     (insta.rs/docs/advanced, /cli).
9. **Goldens are stamped with the OpenSCAD version and backend, and checked
   against them.** Prefer measured properties (volume, bounds, pieces with
   tolerance) over exact mesh text.
   - Evidence: Kintel, "exact vertex coordinates and tessellation is hard to
     guarantee"; `edbc49b3`/`ec3a2e3f` precision changes; about 2e-6 between CGAL
     and Manifold (P); NopSCADlib c14n is noisy across versions.
10. **Canonicalise mesh output in a declared way** before hashing or diffing:
    facet order, rotation to the lowest vertex, `-0`, explicit rounding. Sniff
    ASCII vs binary.
    - Evidence: NopSCADlib c14n; P's hash; 33 binary-only parsers and
      1 ASCII-only parser.
11. **Inject values through one typed encoder, and validate the names.**
    - Evidence: openscad-test's unquoted `set_vars`; `-D nosuch=1` ignored
      silently; iLOX's text-match guard; `json.dumps` in two repos;
      belfryscad's literal converter.
12. **Treat touching as its own outcome.** Do not collapse empty, touching and
    overlapping, and test fit from both sides.
    - Evidence: `00-prior-art.md` §5 probe check; union-find merges edge contact;
      battpack/iLOX brackets; Machinome `assertBlockedBeyond`+`assertFreeWithin`
      and "no epsilon on interference".
13. **Make parametrization first-class, with stable case ids and a per-case
    expected failure.**
    - Evidence: `-D` matrices, CSV ladders and registry sweeps rebuilt in my repos;
      none in BOSL2 or openscad-test; pytest `parametrize` + `pytest.param(…,
      marks=xfail)`; Machinome's rerunnable failing instant.
14. **Every subprocess gets a real deadline and is killed when it passes it.** Each
    test gets its own temp dir.
    - Evidence: the openscad-test and belfryscad timeouts do not kill; 0 of 34
      runners set a timeout; UnitTestSCAD's fixed temp names; bayonet-lock leaks
      its `mkdtemp`.
15. **Strict manifest parsing**: unknown keys, duplicate names and malformed
    patterns are errors.
    - Evidence: openscad-test `expect_sucess`; DraftSCAD's `! grep` with exit 2.
16. **Point failures at the test's own line**, with expected / actual / delta.
    - Evidence: BOSL2 errors name `utility.scad:972` and temp files; the
      EXPECT/GOT/DELTA report is the part that works.
17. **The harness tests itself.** Every check kind has a fixture it must fail
    on.
    - Evidence: OpenSCAD's alphafail self-test is commented out; P's
      "could not fail" tests; my conventions' "break it once" rule; NopSCADlib's
      -1 that blesses.
18. **Opt-in groups**: slow, known-bug, and an advisory lane on a newer version.
    The version is pinned for the reference lane.
    - Evidence: OpenSCAD's Heavy/Bugs configurations; P's pin and
      advisory lane; my conventions' sha256 pin.
19. **One oracle**: CI runs the real OpenSCAD binary.
    - Evidence: belfryscad's evaluator differs (echo stripping), and BOSL2 CI no
      longer runs OpenSCAD.
20. **Keep it small, and test it from day one.**
    - Evidence: OpenSCAD's harness grew from 140 lines to more than 2.8k and the
      maintainer warns against copying it; UnitTestSCAD rotted with an untested
      Node toolchain.

**Anti-patterns** (each seen at least once):

- Overwriting goldens automatically on change (NopSCADlib).
- Writing a golden before or regardless of the run's result (OpenSCAD driver,
  lindenmayer).
- Accepting "any error" as an expected failure (openscad-test, `shouldfail.py`,
  iLOX `rejected_inputs`).
- Coverage by test *name* (BOSL2 `func_coverage.py`, the `test_foo` stub).
- A positional parameter that can be either a tolerance or a message (BOSL2
  `assert_approx`).
- Counting results by parsing glyphs or free text (SpecSCAD; UnitTestSCAD's type
  guessing).
- Matching diagnostics by substring (the five `"empty"` repos; tube-bender `inf`).
- A comparator whose error path passes (NopSCADlib -1; OpenSCAD
  `compare_json`'s `except err`).
- A timeout that does not kill (openscad-test, belfryscad).
- Reading an output file without checking it came from this run (battpack,
  bayonet-lock).
- Exact-string comparison of printed floats (lindenmayer, bayonet-lock,
  DraftSCAD).
- A known-failure list keyed by name without its reason (tube-bender).
- Copying a runner into each repo: about 7.2k lines across 46 files with
  divergent defects (my survey of my repos; §a.5 table).

---

## (d) Unverified / open

- **The belfryscad echo-stripping mismatch** with openscad-test's `"ECHO: …"`
  idiom was read, not run, because belfryscad is not installed.
- **`--enable=predictible-output`**: whether it makes mesh exports byte-stable
  across runs and platforms is **unverified**. Kintel suggests it. Area 3 owns
  this.
- **dotSCAD's expected values** look pasted from echo output (6 significant
  digits): an inference.
- **UnitTestSCAD** may capture ECHO from stdout only: not run.
- **SpecSCAD `list_equal([], [])`**: not run.
- **lindenmayer**: whether rounding at 1e-6 flips in practice.
- **The DraftSCAD malformed-regex pass** was verified with this shell's `grep`,
  which is a ugrep function. GNU grep also exits 2 on a bad regex according to its
  manual. Not run under GNU grep.
- **Counts from the survey script** (34 runners, the 0.01 epsilon in ~28,
  13 probe repos) were not re-run by hand. The 46-file and 7.2k-line totals are
  from my survey of my repos, which is not in this repository.
- **Open for synthesis** (`05-synthesis.md`):
  - Whether in-language collection of results (principle 6) is cheap and robust
    enough given OpenSCAD's recursion and echo limits. Area 2 has the facts.
  - Whether goldens should exist at all for meshes, or only for echo/CSG plus
    measured properties.
  - Whether 2021.01 support is in scope. If it is, DEPRECATED scanning and a
    CGAL-era golden lane are required.
