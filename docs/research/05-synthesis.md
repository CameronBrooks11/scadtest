# 05: Synthesis: what the research forces, and the smallest design that respects it

This file draws on 01–04. Each fact below cites the file that holds its
evidence. Facts marked ✔ I re-ran independently on 2026-12-05, on both
2021.01 and 2026.10.03. This is a proposal: §4 lists the decisions that are not
mine to make.

## 1. Facts that constrain the design

**The process boundary**

| # | Fact | Consequence |
| --- | --- | --- |
| F1 | ✔ Failed asserts, unknown names and missing libraries exit **0** for text exports. Mesh exports exit 1 on "empty", which also covers a clear probe and `cube(0)`. (01 matrix A) | The exit code is never the verdict. |
| F2 | ✔ With `--export-format echo -o -`, every message goes to stdout, in order, and stderr stays empty. Geometry is not evaluated. (01 §2) | One channel, cheap. All value-level tests run this way. |
| F3 | ✔ The first `ERROR` ends evaluation. No `try` exists at any ref. (01 §4, 02 §1) | One process reports at most one assertion failure. In-language checks must **not** assert. An *expected* failure needs its own process. |
| F4 | ✔ On the nightly, geometry built before an error is still exported, with exit 0. 2021.01 exits 1. (01 §4) | A geometry result counts only if its run printed no `ERROR`. |
| F5 | ✔ A failed export leaves the previous output file in place. (01 §8; it caught me while re-checking) | Use a fresh temporary directory per run, never a reused path. |
| F6 | `-q` hides everything but errors, even in the echo file. `--hardwarnings` never affects `ERROR`, differs between versions, and misses warnings raised inside error handling until master. (01 §2–3) | Never pass `-q`. Classify `WARNING` lines in the runner, not through `--hardwarnings`. |
| F7 | Library lookup order: the file's own directory, then `OPENSCADPATH`, then `$HOME/.local/share/OpenSCAD/libraries`, then bundled libraries. A missing library is only a warning. (01 §6) | The runner sets `OPENSCADPATH` and `HOME` explicitly. A missing `use` fails the test. |
| F8 | ✔ `-D` is pasted as code into **every** parsed file, libraries included, and an unknown `-D` name is silently ignored. (01 §5, 02 §8) | Runner-injected names are `$`-prefixed and namespaced. Parameter names are checked against what the test declares. |
| F9 | A process starts in about 24–35 ms. Echo and CSG output are byte-stable. (01 §7) | One process per case is affordable. |

**Values inside the language**

| # | Fact | Consequence |
| --- | --- | --- |
| F10 | `echo`/`str` print 6 significant digits. Strings print raw and unescaped, so a value can forge a line. The assert message rounds the literals it prints. (02 §2, §6) | Results leave the process as one escaped, nonce-tagged line per check, with numbers formatted exactly in-language (02 §2.5). |
| F11 | ✔ Vector `+`/`-` silently truncate, `nan` is truthy, `nan != nan`, and an unknown function gives `undef`, so `undef == undef` passes. (02 §5) | The comparison functions check type and length first. A check whose operand is `undef` fails unless `undef` was the expected value. |
| F12 | A list comprehension over a range of 1e6 or more yields `[]`. In 2021.01 a module-level `for` over 1e4 or more runs zero times. (02 §6) | Count the results against the declared checks. Zero checks is a failure (04 principle 7). |
| F13 | `$preview` is true under echo export and false under STL. (02 §9) | The runner states which mode a case ran in. Geometry cases run with `$preview=false`. |

**Geometry**

| # | Fact | Consequence |
| --- | --- | --- |
| F14 | ✔ Whether exact contact comes back empty depends on the backend: CGAL gives a zero-volume face with exit 0, Manifold gives empty with exit 1, and Manifold gives a zero-volume mesh when the faces are off by a few ULPs. (03 matrix) | "Empty" is not a geometric answer. Classify by **volume with a stated tolerance**. Touching, and clear by at least g, each need a second, grown probe. |
| F15 | ✔ ASCII STL from the nightly and RC1 writes shortest round-trip doubles with deduplicated vertices. Binary STL and 3MF are float32. 2021.01 writes 6 significant digits in every text format. (03 §3) | Measure ASCII STL with a stdlib parser. **2021.01 cannot support exact geometry checks.** |
| F16 | `--summary-file` gives a bounding box, but no volume or component count. It needs a full render, is missing on 2021.01, and loses `geometry` under lazy-union. (03 §2) | Not needed: the ASCII STL gives the bounding box too. One mechanism instead of two. |
| F17 | Manifold renders in 0.05–1.5 s; CGAL is 10–60× slower; nothing is cached between processes. A `minkowski` grow costs 20 times more than axis shifts. (03 §6) | Geometry cases are the expensive tier. Grow by axis shifts by default, and only conservatively (a cube, never an inscribed sphere). |
| F18 | Exact mesh goldens are not stable: Manifold `minkowski` gives a different mesh each run, 3MF gets a UUID, and backends disagree at 1e-8 to 1e-7 relative. (03 §8) | No mesh-text goldens. Goldens hold measured values with tolerances, stamped with version and backend. |

## 2. The smallest design that respects them

**Two components, one oracle: the real `openscad` binary.**

1. **`scadtest.scad`**: an in-language library the user `use`s. It holds:
   - comparison functions (`eq`, `approx` with named `abs`/`rel` tolerances,
     type and length checks first) that **return results and never assert**;
   - a `check(name, result)` that echoes one escaped line:
     `<prefix> <nonce> <seq> pass|fail <name> <exact operands>`;
   - a `case(name)` selector, so one `.scad` file can hold several cases:
     - in list mode it echoes each case's name;
     - in run mode it returns true only for the case the runner selected, via
       `-D $scadtest_case=…`;
     - it works with `if` around geometry, so it needs no features newer than
       2021.01.
2. **The runner, a CLI.** For each test file it:
   - runs one discovery pass (list mode), then one process per case;
   - runs each process in a fresh temporary directory, with a pinned
     environment (`OPENSCADPATH`, `HOME`), a deadline that kills, and no `-q`;
   - reads the echo stream, classifying lines by known prefix;
   - decides the verdict in this order: any `ERROR` → error; checks missing
     against what was declared → incomplete; zero checks → fail; any fail →
     fail; otherwise pass. Warnings fail by default.
   - For an **expected-failure** case, requires an `ERROR` whose assert message
     matches the user's pattern. Any other error, or none, fails.
   - For a **geometry** case, exports ASCII STL and measures volume, bounding
     box, component count and closedness with stdlib code. A result counts only
     when the run had no `ERROR` (F4). Probes report `clear`, `touching` or
     `overlap(v)` against an explicit tolerance.
   - Takes **parameters** as a declared matrix, encoded through one typed
     `-D` encoder, with every name checked.
   - Writes **goldens** (measured values and exactly formatted numbers, never
     mesh text) only with `--update` and only from a clean run, and shows the
     diff.

**Deliberately left out of v1:** PNG and visual diffs, mesh-text goldens,
coverage, `--summary` JSON, CSG-structure assertions, parallel runs beyond one
`-j`, and plugins. Each can come later without changing the two components.

## 3. Version rule (proposal)

- **Value tests:** 2021.01, 2026.11 (RC or final) and current nightlies. The
  echo channel and `use`/`$`/`chr`/`ord` behave the same on all three (01, 02).
- **Geometry tests:** need a binary whose ASCII STL is exact (F15), detected by
  probing once per run: export a known cube offset by `0.1+0.2` and read it
  back. On 2021.01 they **stop with a stated reason**, never a pass.
- **Recorded per run:** `--version` output and the backend, in the report and
  in every golden. A golden made on another version or backend gives a
  `mismatch` result, not a pass and not a silent re-baseline.
- **Not depended on:** `object()`, `--summary`, `--backend` (passed only when
  the user asks), and any `--enable` feature. Nothing branches on version
  except the geometry probe.

## 4. Decisions

**Decided 2026-12-05:**

1. **The runner** is Python, standard library only.
2. **Tests** are written only in `.scad`, through `check()`, `approx()` and
   `case()`. No manifest.
3. **Versions:** value tests run on 2021.01, 2026.11 and nightlies. Geometry
   tests need exact ASCII STL, checked by a probe; on 2021.01 they stop with a
   stated reason.

The options as they were put:

1. **Runner language.**
   - Python stdlib only: what the 34 existing runners already use, the mesh
     parser is about 120 lines, and it installs with `uv tool` or pip.
   - Rust: a single binary like scadman, and could later become `scadman test`.
2. **Where tests are declared.**
   - Entirely in `.scad`, through `case()` and `check()` (proposed: one
     language, no second file format).
   - Or `.scad` plus a manifest (TOML) for matrices and expected failures, as
     openscad-test does.
3. **Whether 2021.01 is supported at all for value tests** (proposed yes,
   because it costs nothing), or nightly and 2026.11 or later only.
4. **Name and home.** `scadtest` is free as of 2026-12-05:
   - PyPI `scadtest` and `scad-test` both return 404;
   - crates.io `scadtest` returns 404;
   - on GitHub, `gh search repos scadtest` finds only stale, 0-star
     repositories, none newer than 2024.

   Still to decide: a personal account or an org, and public from the start
   or not.

## 5. Still open from the research

- An RC1 or master binary was never run: the master-only `--hardwarnings`,
  `-q` and `-p` fixes are known from source only (01).
- When ASCII STL first got shortest round-trip doubles. The probe in §3 makes
  this moot for the runner, but the docs should state it (03).
- Why 2021.01 STL export was nondeterministic once in 5 runs (01, 03).
- Is a `.scad` that `include`s user code able to read the nonce? Yes (02), so
  the nonce stops only accidental forgery, which is acceptable: tests are the
  user's own code.
