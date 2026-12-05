# scadtest research: how OpenSCAD actually behaves

The design waits until these questions have answers. A test library built on a
wrong belief about OpenSCAD produces checks that pass both ways. battpack's
probe check on touching parts is the example already found
(`00-prior-art.md` §5).

## Rules for every finding

- **Evidence or "unverified".** Each claim cites one of:
  - a source location, `file:line` at a named ref;
  - a command run on a named binary, with its output.

  A claim with neither is marked **unverified**.
- **Three reference points:**
  - `openscad-stable` = **2021.01** (apt);
  - `openscad` = **2026.10.03** nightly;
  - the source at `openscad-2026.11-RC1` and at `master`
    (`da3cfdd2`, 2026-12-04).

  Use any clone of `https://github.com/openscad/openscad` with its tags.
- **Clean room.** BOSL2, openscad_test, NopSCADlib and the rest may be read for
  ideas and for what they got wrong. No code is copied. Each file credits the
  ideas it borrows, by name.
- **Prefer the simplest mechanism that is correct.** Record when a feature is
  experimental (`--enable`), nightly-only, or absent from 2021.01. Whether to
  support 2021.01 is a design decision; the research supplies the facts it needs.

## Versions: a fact of life, not a feature

OpenSCAD's releases are slow and irregular. Release tags in the source:
2015.03 (with patch releases up to 2016-02), **2019.05**, **2021.01**
(tagged 2021-01-31), then nothing stable for almost six years. 2026.11 has
RC0 (2026-10-31) and RC1 (2026-11-22). Meanwhile nightly snapshots
(2026.10.03 here) are what most active users and CI run: Manifold, `--summary`,
`--backend`, the reworked `--hardwarnings`. Distro packages still ship 2021.01.

How the research handles this:

- Each finding says which of 2021.01, 2026.11-RC1 and nightly it holds for.
  Where they differ, it says how a runner tells which one it is running
  (`openscad --version`, `version()`, feature probing).
- The synthesis proposes one simple support rule. Leaning towards: the current
  release, the newest nightly, and the newest RC when one exists, with
  2021.01 only where it costs nothing. Anything that needs a newer binary
  should fail with a clear message, not with a silent wrong answer. The rule
  is decided there, once, and nothing gets built around a version except where
  a behaviour difference would make a check lie.
- 2026.11 final may ship during the build. The design must not depend on
  whether it has.

## Areas

| # | File | Question |
| --- | --- | --- |
| 0 | `00-prior-art.md` | What exists already: OpenSCAD's own mechanisms, test frameworks built for it, general tools applied to it, how people make do without one, and a false pass found in practice. |
| 1 | `01-process-boundary.md` | What a test runner can observe from outside: exit codes, streams, message kinds and their format, `--hardwarnings`, how far a run gets after an error, export formats, `-D`/`-p`/`-P`, stdin and stdout, determinism, and how libraries are resolved (`use`/`include`, `OPENSCADPATH`). |
| 2 | `02-values-in-language.md` | What can be tested inside the language: `assert` semantics, how numbers, strings, vectors, `undef`, `nan` and `inf` are printed and compared, float formatting in `echo`/`str`, recursion and size limits, `function` literals, special variables, and how a test result can leave the process unambiguously. |
| 3 | `03-geometry-observation.md` | What can be learned about geometry, and how: the CSG tree, `--summary` JSON, mesh exports (volume, components, bbox), Manifold vs CGAL, empty vs touching vs overlapping (battpack), 2D vs 3D, `$preview`, `render()`, `import()` of a reference, experimental features, cost per check. |
| 4 | `04-design-lessons.md` | What earlier test tools did, what it cost them, and where they broke: OpenSCAD's own test harness, BOSL2 and openscad_test, NopSCADlib, dotSCAD, UnitTestSCAD, and the patterns in my 48 repos. Ideas only. |

## Synthesis (after 1–4)

`05-synthesis.md`: the smallest set of mechanisms that is correct, the decisions
they force (supported versions, whether a test is written in `.scad` or in a
host language, the runner's language, what goes in the test file format), and
the open questions that remain.

## After the synthesis

- `06-spike.md`: the milestone-0 spike that proved the mechanisms on both
  binaries, and the corrections it forced.
- `fixtures/`: the fixtures and scripts behind 01–04.
