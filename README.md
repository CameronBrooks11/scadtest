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
st_case("gear is one closed solid") st_measure("gear", shells = 1) gear(teeth = 20);
```

## Development

```sh
just setup    # dev dependencies (uv)
just check    # format, lint, type-check
just test     # tests; set OPENSCAD to choose the binary
```

## License

MIT
