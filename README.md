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

st_case("gear is one closed solid")
    st_measure("gear", shells = 1, size = [44, 44, 8], len_tol = 0.01) gear(teeth = 20);
st_case("gears mesh without colliding")
    st_disjoint("pair", vol_tol = 1e-6) { gear(teeth = 20); translate([42, 0, 0]) gear(teeth = 20); }
```

```sh
scadtest tests/          # each case in its own openscad process; exit 0 only if all pass
```

Value checks, cases and expected failures work on OpenSCAD 2021.01 and later.
Geometry checks need exact STL export, which 2026 builds have and 2021.01 does
not: there they are reported `unsupported`, never passed. Next is `set=` for
Customizer-style parameter overrides; see the milestones in the spec.

## Development

```sh
just setup    # dev dependencies (uv)
just check    # format, lint, type-check
just test     # tests; SCADTEST_BINARIES="openscad-stable openscad" runs the
              # end-to-end tests on each binary (default: openscad)
```

## License

MIT
