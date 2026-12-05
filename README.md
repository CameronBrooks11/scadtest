# scadtest

A native test framework for OpenSCAD. You write tests in `.scad`, and the real
`openscad` binary judges values, expected failures and measured geometry.

> **Status:** 0.x. Every v1 feature of the
> [specification](https://github.com/CameronBrooks11/scadtest/blob/main/docs/spec.md)
> is implemented. Until 1.0.0 a minor release may change the API; the
> [changelog](https://github.com/CameronBrooks11/scadtest/blob/main/CHANGELOG.md)
> says how.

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
pip install scadtest     # Python 3.11 or later, no dependencies; bundles scadtest.scad
scadtest tests/          # each case in its own openscad process; exit 0 only if all pass
```

Value checks, cases and expected failures work on OpenSCAD 2021.01 and later.
Geometry checks need exact STL export, which 2026 builds have and 2021.01 does
not: there they are reported `unsupported`, never passed.

`st_case(name, set = [["height", 50]])` runs one case with top-level variables
overridden, as the Customizer does. A name that the test file, or a file it
`include`s, does not assign is an error, not a silent test of the default.

## Development

```sh
just setup    # dev dependencies (uv)
just check    # format, lint, type-check
just test     # tests; SCADTEST_BINARIES="openscad-stable openscad" runs the
              # end-to-end tests on each binary (default: openscad)
```

## License

MIT
