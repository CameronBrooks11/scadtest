# scadtest

A native test framework for OpenSCAD. You write tests in `.scad`, and the real
`openscad` binary judges values, expected failures and measured geometry.

> **Status:** pre-alpha. The design is in [docs/spec.md](docs/spec.md);
> the runner is being built.

```openscad
use <scadtest.scad>
use <../gears.scad>

st_eq("pitch radius", pitch_radius(teeth = 20, mod = 2), 20);
st_approx("involute end", involute(30), [0.5, 0.0898], abs = 1e-4);

st_case("rejects zero teeth", fails = "teeth must be > 0") gear(teeth = 0);
```

```sh
scadtest tests/          # each case in its own openscad process; exit 0 only if all pass
```

Value checks, cases and expected failures work today, on OpenSCAD 2021.01 and
later. Geometry checks (`st_measure`, `st_disjoint`, …) and `set=` overrides
are next; see the milestones in the spec.

## Development

```sh
just setup    # dev dependencies (uv)
just check    # format, lint, type-check
just test     # tests; SCADTEST_BINARIES="openscad-stable openscad" runs the
              # end-to-end tests on each binary (default: openscad)
```

## License

MIT
