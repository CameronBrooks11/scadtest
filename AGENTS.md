# AGENTS.md

Instructions for AI coding agents working in this repository.

## Project

scadtest is a test framework for OpenSCAD. Tests are written in `.scad` against
`scadtest.scad`, and a Python runner judges them with the real `openscad`
binary: values, expected failures, and measured geometry. The design contract
is `docs/spec.md`; read it before changing behaviour.

## Stack

- **Python** ≥ 3.11, **standard library only at runtime**. uv for development.
- **OpenSCAD**: 2021.01 (value tests) and 2026.11 or nightlies (geometry too).
- **Tooling:** ruff (format and lint), pyright, pytest.

## Layout

```
src/scadtest/          # runner (Python) and scadtest.scad
tests/                 # unit tests (no OpenSCAD) and integration tests (need OpenSCAD)
docs/spec.md           # the specification
```

## Commands

```sh
just setup        # install dev dependencies
just fmt          # format and auto-fix
just check        # format-check + lint + typecheck (CI-equivalent)
just test         # run tests; SCADTEST_BINARIES="a b" runs the end-to-end tests on each
                  # binary (default: $OPENSCAD, else openscad); a missing one is skipped by name
```

## Conventions

- **Runtime dependencies stay at zero.** Development dependencies go in
  `[dependency-groups]`.
- **The `.scad` side reports and the Python side decides.** Comparison
  semantics live in Python.
- **Never trust OpenSCAD's exit code alone.** Read the message stream. See spec
  §9 for the verdict order.
- **Every verdict and every check kind has a fixture that must produce it**
  (spec §11.1). A change that can't make its fixture fail is not tested.
- **A check over a collection also asserts the collection's size**, so it
  cannot pass on an empty one.
- **A user-visible change adds a line under `[Unreleased]` in `CHANGELOG.md`.**
  The version lives only in `src/scadtest/__init__.py`. The versioning rules are
  in the changelog's header.
- Public `.scad` names start with `st_`, private ones with `st__`, and runner
  variables with `$st_`.
- In OpenSCAD output, never emit `%` followed by a digit: on 2021.01 it aborts
  the process with exit 134.

## Constraints

- Do not add runtime dependencies.
- Do not reimplement OpenSCAD evaluation or geometry. The binary is the
  oracle.
- Do not commit secrets or credentials.
- Do not add AI attribution to commits or PR descriptions — no co-author
  trailers, session links, or "generated with" footers.
- Do not let a check report success when it could not run. A check that does
  not apply may pass, but must name itself as skipped; one that could not
  complete must not exit 0.
