# 00: Prior art for testing OpenSCAD

Survey date 2026-12-05. Stars and dates are from the GitHub API that day
(`pushed_at`, the last push to any branch). Behaviour checks were run on
`OpenSCAD version 2026.10.03`.

§5 is a false pass found in one of my public libraries. My survey of my own
repositories is kept out of this repository.

## 1. What OpenSCAD itself gives you

| Mechanism | Since | Checks | Cannot check |
| --- | --- | --- | --- |
| `assert(cond, msg)`, `echo()`, `is_num`/`is_list`/… | 2019.05 (`is_function` 2021.01) | any value | geometry: the language cannot ask a shape its volume, bbox or overlap |
| `-o x.echo` / `.ast` / `.csg` / `.term` | 2015.03; no full render needed since 2021.01 (PR #3329) | golden echo/CSG output | — |
| `--hardwarnings` | 2019.05; extended to PNG/echo after 2021.01 (PR #3743) | turns warnings into failures | asserts (see below) |
| `--check-parameters`, `--check-parameter-ranges` | 2019.05 | unknown or out-of-range module arguments | — |
| `--export-format` | 2021.01 | — | — |
| `--summary geometry\|bounding-box\|…` + `--summary-file` (JSON) | PR #3877, 2021-09: nightly only, first stable in 2026.11 (now at RC) | bounding box, facet count, convexity | **no volume field** |
| `--backend CGAL\|Manifold` | 2024-09 (#5235); Manifold default 2025-08 (#5833) | — | CGAL and Manifold tessellate differently, so goldens depend on the backend |
| `--enable predictible-output` | nightly | intended for deterministic output; **untested** | — |
| `-d depfile` | long-standing | lets make re-render only changed parts | — |

### The exit code cannot be trusted

Verified on 2026.10.03:

| Case | Exit |
| --- | --- |
| `assert(1==2); cube(1);` → `.csg` | **0**, `ERROR:` only on stderr |
| `assert(1==2);` alone → `.csg` | **0** |
| same → `.echo` | **0**, error appears only inside the file |
| `cube(1); assert(false);` → STL | **0**, STL written |
| `assert(1==2); cube(1);` → STL | 1 |
| assert inside a called module → STL | 1 |
| empty top-level object | 1 |
| warning | 0, or 1 with `--hardwarnings` |

So every harness has to scan the output for `^ERROR`/`^WARNING`.
My own OpenSCAD repos' conventions already say so.

### OpenSCAD's own test suite

- Lives in `openscad/openscad` (10.8k★): CTest plus `tests/test_cmdline_tool.py`.
- Diffs echo, AST, CSG term, exports and PNG output against `*-expected.*` files.
  PNGs are compared fuzzily (`image_compare.py`, 3×3 blocks, tolerance 8).
- The maintainer advised against copying it (list, Oct 2025).

## 2. Frameworks built for OpenSCAD

| Project | Activity | Approach | Limit |
| --- | --- | --- | --- |
| **BOSL2 tests** ([BelfrySCAD/BOSL2](https://github.com/BelfrySCAD/BOSL2)) | 2.5k★, 2026-12-04 | 52 `.scadtest` files, about 909 tests; `assert_equal`/`assert_approx`; CI requires ≥99% of functions to have tests (`func_coverage.py`) | Functions only; rendered doc examples are its only geometry check (per a maintainer) |
| **openscad-test** ([BelfrySCAD/openscad_test](https://github.com/BelfrySCAD/openscad_test)) | 0★, 2026-07-21; PyPI 1.2.4 | TOML `[[test]]` entries: `script`/`script_file`, `set_vars` (passed as `-D`), `expect_success`, echo and warning substring checks, timeouts, `-j` parallel runs | No geometry. `expect_success=false` passes on **any** error, a typo included; it cannot require a particular error message |
| **belfryscad** ([BelfrySCAD/belfryscad](https://github.com/BelfrySCAD/belfryscad)) | 27★, 2026-12-03 | `--test` runs the tests in-process; BOSL2's `run_tests.sh` uses it first and falls back to openscad-test | Version numbering not reconciled |
| **dotSCAD** `test/` | 938★, 2023-01 | Its own `unittest.scad` (`assertEqualPoints`, …) | Functions only |
| **relativity.scad** | 176★, 2024-08 | `*.test.scad` scripts | Functions only |
| **NopSCADlib** | 1.7k★, 2026-11-30 | Renders every part to PNG and builds a catalogue, makes PNG diff files for review, canonicalises STL (`c14n_stl.py`) so git diffs are meaningful, tracks render times | A person reviews the diffs; nothing passes or fails automatically |
| **MCAD** | 705★ | py.test smoke tests | Syntax errors only |
| **UnitTestSCAD** | 21★, 2024-05 | Node harness with Jest-style assertions | Dormant (Travis CI) |
| **SpecSCAD** | 4★, 2025-06 | describe/it/expect for functions | Only the description was read |
| **Testcard** (oampo) | 0★, 2014-10 | User-space test framework | Dead |
| **OpenSCAD_DocTest** | 2★, 2014-07 | Tests written into the docs | Dead |

## 3. General tools applied to OpenSCAD

- **pytest with trimesh or numpy-stl, shelling out to `openscad -o x.stl`**: the
  pattern people describe most often. It checks watertightness, volume, bounds and
  component count. **No maintained package of it was found.**
- **Machinome (formerly solid-node)**: "test-driven CAD", with a `TestCase` that has
  mesh assertions such as intersection across animation steps. The repo could not
  be resolved; about 3★.
- **Python front-ends** (SolidPython 1.3k★, SolidPython2 251★, openpyscad 126★):
  no geometry test harness.
- **PythonSCAD** (135★): a fork with native Python, partly upstreamed. The nightly
  has `--enable python-engine` and `--trust-python`. Whether it exposes
  measurement to Python is **unverified**.
- **CI actions** (openscad-build-action, openscad-actions, SCADPipeline, …): they
  render or export and gate only on the exit code, which §1 shows is unreliable.
- **Static tools**: SCA2D (linter, PyPI 0.4.0), openscad-LSP (174★), formatters.
  None checks behaviour.
- **Contrast**:
  - CadQuery (6.2k★) and build123d (4.0k★) compute volume and bbox directly on an
    exact B-rep inside pytest. This is the usual reason people give for leaving
    OpenSCAD.
  - JSCAD exposes measurement functions to any JS test runner.

## 4. How people make do without a framework

- Golden `.echo` / `.csg` / canonicalised-mesh files, diffed in CI
  (OpenSCAD's own suite, NopSCADlib, list users).
- Rendering every part in CI to catch empty objects and CGAL/Manifold errors.
- PNG snapshot diffs reviewed by a person.
- Defensive `assert`s at the top of modules, plus `--hardwarnings`.
- Customizer sweeps (`-D`, `-p`/`-P`).
- Printing the part and checking it by hand, or moving to CadQuery or build123d.
  This comes up anecdotally; no figures were found.
- Threads: list "Automated Testing" (Oct 2025); the UnitTestSCAD announcement
  (2017).

## 5. A false pass in practice: parts that exactly touch

Checked 2026-12-05 in a copy of
[battpack-scad](https://github.com/CameronBrooks11/battpack-scad), whose tests check
that neighbouring holders are clear with an intersection probe.

The probe treats an intersection of ≤ 0.001 mm³ as clear, so that a cell can
rest on its lip. Neighbour probe at `MOVE=[0,0,0]`, OpenSCAD 2026.10.03
(Manifold):

| `connector_allowance` | Result | Intersection volume | Verdict |
| --- | --- | --- | --- |
| 0.2, 0.02 | empty, exit 1 | — | clear |
| **0** (faces coincide) | exit 0 | 1e-15 to 1e-13 mm³ | **clear** |
| −0.02 | exit 0 | 1.77 mm³ | touches |

With the default set to 0 (in both `battpack.scad` and the test's `DEFAULTS`),
the full suite ran in 8 s and exited 1. But the failure came from the
**piece-count** check ("the grid is 4 separate holders: 1 pieces"). Every
"neighbours … are clear" check still printed `ok`. So the probe on its own
cannot tell exactly touching from clear. In battpack a second check catches it,
because faces that coincide share vertices and merge the pieces. A repo that
has a probe but no piece count would not catch it. A test library has to
separate the outcomes it collapses: empty, touching (zero volume, shared
boundary), and overlapping.
