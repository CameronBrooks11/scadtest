# Changelog

All notable changes to scadtest are recorded here, newest first, in
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format.

## Versioning

scadtest follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
The public API it versions is:

- the `st_*` modules of `scadtest.scad`, and what they accept;
- the `scadtest` command: its options and exit codes;
- the JSON report written by `--report`.

Before 1.0.0, a minor release (0.x.0) may break any of these, and the entry
says how. A patch release (0.x.y) never does.

The result protocol between `scadtest.scad` and the runner has its own version,
`scadtest/1` (spec §6). It changes only when the record format does. The
library and the runner always ship together, so a mismatch between them is an
installation error, not a compatibility case.

Releases are tagged `vX.Y.Z` on `main`. The version lives in one place,
`src/scadtest/__init__.py`. Pushing the tag runs `release.yml`, which
publishes to PyPI once the `pypi` environment approves it.

## [Unreleased]

## [0.1.0] - 2026-12-05

The first release: every v1 feature of the specification.

### Added

- `scadtest.scad` with `st_eq`, `st_approx` (named `abs` and `rel`
  tolerances), `st_true` and `st_case` (with `fails=` for expected failures).
  A file without cases is one implicit case.
- The `scadtest` runner:
  - each case runs in its own `openscad` process through an `include`
    wrapper, with a deadline that kills it;
  - verdicts `pass`, `fail`, `error`, `incomplete` and `timeout`, decided in
    the order of spec §9;
  - OpenSCAD's type-strict equality, implemented in Python;
  - exact numbers in failure reports;
  - a human report and a JSON report (`--report`);
  - `-k`, `-j`, `--timeout`, `--warnings`, `--path`, `--openscad`,
    `--backend`, `--list` and `--lib`;
  - exit codes 0, 1, 2, 5 and 64.
- Geometry checks, each alone in a case:
  - `st_render`: the part is not empty and is closed;
  - `st_measure`: volume, bounding-box size and shell count, each against an
    explicit tolerance;
  - `st_disjoint` and `st_overlap`: the intersection volume of two parts,
    with touching treated as disjoint;
  - `st_clearance`: the second part grown by a cube of half-width `gap`.

  The runner exports each case to ASCII STL in stages, measures them with no
  dependencies, rejects an empty or open part, and refuses to measure a stage
  that printed an `ERROR`. Geometry drawn outside the cases is an error for the
  file and for each of its geometry cases.
- Verdict `unsupported`: geometry checks on a binary whose STL export is not
  exact. OpenSCAD 2021.01 exports 6 significant digits, so it gets this
  verdict, found by a capability probe rather than a version check.
- `set=` on `st_case`: runs one case with top-level variables overridden
  through `-D`, in its run and each geometry stage. Values pass exactly,
  including inf, nan and `-0`. Each name must be assigned at the top level of
  the test file or a file it `include`s, read from one `.ast` export per file:
  OpenSCAD silently ignores an unknown `-D`, so a typo is an error instead of
  a test of the default. Geometry outside the cases is checked once per
  distinct `set`.
- Supported OpenSCAD versions: 2021.01, 2026.11 and nightlies. Tested on
  2021.01, the 2026.10.03 nightly and 2026.11-RC1.
- The specification (`docs/spec.md`) and the research behind it
  (`docs/research/`).

[Unreleased]: https://github.com/CameronBrooks11/scadtest/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/CameronBrooks11/scadtest/releases/tag/v0.1.0
