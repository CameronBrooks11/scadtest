# 03: What can be learned about geometry, and at what cost

Binaries: `openscad-stable` = 2021.01 (CGAL only); `openscad` = 2026.10.03
nightly, `--backend Manifold` (default) or `--backend CGAL`. Source refs:
`openscad-2021.01`, `openscad-2026.11-RC1` (2127234b), `master` (da3cfdd2), and
`81ade7d3` (last master commit on or before 2026-10-04, the nightly's date),
all in the clone named in `README.md`. Experiments ran in a scratch dir on a
12-core host; the `.scad` sources are given inline so they can be re-run. The
mesh measurements use a ~120-line stdlib parser (`mesh.py`: signed-tetrahedron
volume, also computed exactly with `fractions.Fraction`; area; components by
shared vertex and by shared edge; count of directed edges without exactly one
opposite edge, called `bad`).

Python: `numpy` imports; `trimesh` and `manifold3d` do not
(`ModuleNotFoundError`). Nothing below needs them.

Ideas credited: the probe check (an intersection that must be empty) and the
piece count come from battpack and my other repos (`00-prior-art.md` §5). The
"assert that fails renders nothing" and "touching passes `empty()`" cases are
partspec #400 and #270. BOSL2 (`~/.local/share/OpenSCAD/libraries/BOSL2`) was
used only as a workload. No code was read for reuse or copied.

## Summary: what a geometry check can reliably measure, how, and at what cost

- **"Is the result empty?" is not a geometry measurement.** Exit 1 plus
  `Current top level object is empty.` means "nothing to export". That outcome
  is the same for a clear probe, a failed `assert` in 2021.01, and `cube(0)`.
  For touching parts the answer depends on the backend and on float noise.
  CGAL returns a zero-volume face, or a 0-facet file with exit 0. Manifold
  returns empty for exact coincidence, but a zero-volume degenerate mesh with
  exit 0 when the coordinates differ by ULPs. It returns a 96-triangle
  zero-volume shell for a pin in a hole. (Matrix below.)
- **Volume is the robust discriminator; the threshold must be explicit.**
  Overlap volume measured from an exact-precision mesh separates "overlap by v"
  from "not overlapping" on every engine. The noise floor depends on the
  backend. Manifold is exact for overlaps down to about 1e-11 × size, below
  which it returns a zero-volume face. CGAL snaps vertices to a 2^-20 mm
  (9.54e-7) lattice, so a 1e-15 overlap comes back as 9.54e-7 × contact area
  (9.54e-5 mm³ on a 100 mm² face). A tolerance of `area × 2^-20 × 2` covers
  CGAL; battpack's 0.001 mm³ sits close to that for large contact faces.
- **"Touching" and "clear by ≥ g" need a second, grown probe, not a cleverer
  reading of the first.** Use `vol(A ∩ grow(B, g)) ≈ 0` for "clear by g", and
  `vol(A∩B) ≈ 0` together with `vol(A ∩ grow(B, ε)) > 0` for "touching". How B
  is grown changes the answer:
  - `minkowski` with `cube(2g)` reaches up to g√3 and is conservative.
  - `minkowski` with `sphere(g)` is **inscribed**: it reaches only
    `g·cos(180/$fn)` along an axis, about 2 % short at `$fn=16`, so the check
    is non-conservative.
  - Six axis shifts `translate(±g·eᵢ)` cost about one intersection and check
    direction only.
- **The measurement substrate:** ASCII STL from nightly, RC1 or master.
  - Vertices are written as shortest round-trip doubles (`export.cc:348`
    master), and vertex strings are deduplicated by exact value, so welding by
    string is exact.
  - Binary STL is float32: two parts 1e-5 apart at x = 1000 weld into one
    non-manifold component.
  - OFF and OBJ write 6 significant digits on 2021.01, the 2026.10.03 nightly
    and RC1; master gained full precision on 2026-11-30/12-01.
  - 3MF stores float32 and gets a random UUID on every export.
  - 2021.01 writes 6 significant digits in every text format, so nothing
    exported from it measures below about 1e-5 relative.
- **`--summary-file` JSON (nightly, RC1, master; not 2021.01) carries the
  bounding box, vertex and facet counts, and a manifold flag ("simple"). It
  carries no volume, no area and no component count.** Area is printed only to
  the text log, with 2 decimals. CGAL's `volumes` is components + 1 for
  disjoint solids. The summary requires a full render. It is not written at all
  when the result is empty (exit 1), and the `geometry` key disappears under
  `--enable lazy-union`.
- **Structure without rendering (`.csg`) is cheap (35 ms startup; 250 ms with
  BOSL2 included) and deterministic within a version, but lossy and brittle.**
  Numbers are written to 6 significant digits (`123456789` → `1.23457e+08`).
  Nesting, default parameters and exponent spelling differ between 2021.01 and
  nightly. A failed `assert` gives exit 0 and an empty `.csg`. It is usable for
  "the module emits a cylinder with r=5" when the value is short, not for
  goldens across versions.
- **Cost model (12 cores, Manifold unless stated):**
  - Process startup: 35 ms.
  - BOSL2 parse: about 210 ms.
  - Simple part: 50 ms (CGAL 100 ms).
  - Threaded rod ∩ nut: 0.45 s (CGAL 4.7 s, 2021.01 5.4 s).
  - Six-shift clearance probe: 1.2 s (CGAL 14 s).
  - `minkowski` clearance probe on the same pair: 27 to 29 s (CGAL 76 to
    184 s; 2021.01 98 to 232 s, measured under load).
  - `minkowski` of a plate with a sphere: 0.3 s Manifold against 19 to 22 s on
    CGAL.
  - Caches live in process memory (`GeometryCache::instance()` singleton), so
    nothing carries between processes.
  - Several `-o` in one process render once (two exports 0.298 s, one export
    0.291 s).
- **Determinism:** STL, OFF and binary STL outputs are byte-identical run to
  run for plain CSG on all three engines. **`minkowski` is not.** Manifold
  output differs every run: 3984 to 4188 triangles, different vertex sets, the
  same volume to the bit, and area equal to 1e-12. CGAL's triangle order also
  varied once in four runs. Cross-backend meshes differ, and so does volume, by
  2e-8 relative on plain CSG and 3e-7 relative after `minkowski`.
  `--enable predictible-output` on the nightly only sorts the export. It does
  not fix the `minkowski` variation or the 3MF UUID, and it became default
  behaviour in RC1 (commit 7e0faf102).
- **2D is cleaner:** exact touching (edge, corner, tangent) always intersects
  to empty on both versions. Snapping is at 2^-16 (2021.01, `clipper-utils.h:8`)
  or 2^-27 ≈ 7.5e-9 (nightly, `ClipperUtils.cc:125`, `DEFAULT_PRECISION = 8`).
  `offset(delta=g)` is exact for straight edges; `offset(r=g)` is polygonal
  (inscribed). SVG and DXF write 6 significant digits on every version, so an
  area measured from them is good to about 1e-5 relative.
- **No in-language geometry query exists.**
  - `import()` as a function reads only `.json` (`builtin_functions.cc:1141`
    master). It is experimental on the nightly and not in RC1
    (`e0a27ff88`, "Un-experimental-ize import(json) and object()").
  - `textmetrics` and `fontmetrics` work without a flag on the nightly.
  - A comparison against a reference mesh must be rendered:
    `difference(){model(); import("ref.stl");}` is exactly empty only on
    Manifold with ASCII STL. Elsewhere slivers of 1e-5 mm³ remain.

## Matrix: two `cube(10)`, B shifted by `10+D` on x (face), x and y (edge), or all three axes (point)

Source:

```openscad
OP = 0; KIND = 0; D = 0; ROT = 0;   // OP 0 ∩, 1 ∪, 2 A−B
off = KIND == 0 ? [10+D,0,0] : KIND == 1 ? [10+D,10+D,0] : [10+D,10+D,10+D];
module A() cube(10);
module B() translate(off) cube(10);
rotate([0,0,ROT]) { if (OP == 0) intersection() { A(); B(); }
  else if (OP == 1) union() { A(); B(); } else difference() { A(); B(); } }
```

Run: `<bin> --export-format asciistl -o out.stl -D OP=… -D KIND=… -D D=… -D ROT=… t.scad`
for 90 combinations on 3 engines. `ROT=30` gave the same verdicts as `ROT=0` in
every cell. Key: **E** = exit 1, "Current top level object is empty."; **F0** =
exit 0, 4-triangle zero-volume face; **N0** = exit 0, file with 0 facets
(edge/point); **V=x** = exit 0, closed solid of volume x mm³. `2-manifold` =
the warning "Object may not be a valid 2-manifold" printed.

### Intersection A∩B

| contact | D | 2021.01 (CGAL) | nightly CGAL | nightly Manifold |
| --- | --- | --- | --- | --- |
| face | +1e-6 | E | E | E |
| face | +1e-9 | F0, 2-manifold | F0, 2-manifold | **E** |
| face | 0 | F0, 2-manifold | F0, 2-manifold | **E** |
| face | −1e-9 | F0 | V=9.54e-5 (snapped) | V=1e-7 (exact) |
| face | −1e-6 | F0 (snapped to touch) | V=1.91e-4 | V=1e-4 |
| edge | 0 / +1e-9 | N0, 2-manifold | N0, 2-manifold | E |
| edge | −1e-9 | N0 | V=9.09e-12 | V≈1e-17 |
| point | 0 / +1e-9 | N0, 2-manifold | N0, 2-manifold | E |
| point | −1e-9 | N0 | V=8.67e-19 | V≈1e-27 |

### Union A∪B: shell components (vertex-shared / edge-shared)

| contact | D | 2021.01 | nightly CGAL | nightly Manifold |
| --- | --- | --- | --- | --- |
| face | +1e-6 | 1/1, 8 bad edges¹ | 2/2 | 2/2 |
| face | +1e-9 | 1/1 (snapped) | 1/1 (snapped) | **2/2** |
| face | 0 | 1/1 | 1/1 | 1/1 |
| edge | 0 | 1/1, 2 bad | 1/1, 2 bad | 1/1, 2 bad |
| point | 0 | 1/2 | 1/2 | 1/2 |

¹ The 2021.01 ASCII STL rounds 10.000001 to `10`, which welds the two cubes in
the file. The geometry was separate; the export was not.

Difference A−B: volume 1000 on every engine and contact. Manifold leaves the
contact face triangulated (18 triangles against 12).

### Contacts made by real transforms (`r.scad`, same commands)

| case | 2021.01 | nightly CGAL | nightly Manifold |
| --- | --- | --- | --- |
| 1. `rotate(30)` each cube separately, faces meet | F0, 2-manifold | F0, 2-manifold | **F0, no warning** |
| 2. pin `cylinder(r=5,$fn=48)` in a hole of the same r (curved faces coincide) | E | E | **exit 0, 96 tris, V=0, 2 shells, 44 bad edges** |
| 3. `scale(1.1) cube(10)` beside `translate([11,0,0]) scale(1.1) cube(10)` (1.1·10 = 11.000000000000002) | F0, 2-manifold | F0, 2-manifold | F0 |
| 4. `rotate(37)` cube, B at `10·[cos37, sin37]` | F0 | F0 | F0 |
| 5. two `cylinder(r=5,$fn=64)` tangent along a line | N0, 2-manifold | N0, 2-manifold | E |

### Sub-ULP overlap scan (Manifold vs CGAL, nightly)

`intersection(){cube(10*S); translate([10*S+D,0,0]) cube(10*S);}`:

| size | D | Manifold | CGAL |
| --- | --- | --- | --- |
| 10 | −1e-10 | V=1e-8 | V=9.54e-5, min x = 10−2^-20 |
| 10 | −1e-11 … −1e-15 | F0 at x = 10+D | V=9.54e-5 |
| 1000 | −1e-10 … −1e-13 | F0 | F0 at x=1000 |
| 1000 | −1e-14, −1e-15 (below the ULP of 1000) | E | F0, 2-manifold |

The battpack failure is case 3 with Manifold. Faces that should coincide
differ by an ULP, and the result is a non-empty, near-zero-volume mesh. battpack
measured 1e-15 to 1e-13 mm³ for it. Its 0.001 mm³ threshold then reads it as
"clear", and nothing in that probe can tell it from a gap.

## Q1. Structure without rendering: `.csg`, `.ast`, `.term`

- **`.csg` is the evaluated tree.** `tree.getString(*root_node, "\t")`
  (`openscad.cc:476-477` master) runs before any geometry evaluation.
  - `module`, `for` and `if` are gone: loops become `group()`, transforms
    become a 4×4 `multmatrix` with values resolved, and defaults are filled in
    (`cylinder($fn = 32, $fa = 12, $fs = 2, h = 3.33333, r1 = 5, r2 = 5, center = false)`).
  - From `m1.scad`:

    ```
    multmatrix([[1, 0, 0, 0.333333], [0, 1, 0, 0.1], [0, 0, 1, 1e-07], [0, 0, 0, 1]]) {
    	cube(size = [2, 3, 4], center = true);
    ```

- **Numbers are written to 6 significant digits:** `1/3` → `0.333333`,
  `1e6+0.5` → `1e+06`, `123456789` → `1.23457e+08`
  (`openscad -o num.csg num.scad`). The CSG is not an exact record, and
  re-rendering it can change the geometry.
- **The text differs across versions:** `1e-07` (nightly) against `1e-7`
  (2021.01); `sphere(..., style = "orig")` is new; BOSL2's `threaded_rod`
  nests `group()` differently (`diff thread.nManifold.csg thread.stable.csg`).
  Size: 190 kB for one threaded rod.
- **Deterministic within one binary:** `cmp m1n.csg m1n2.csg` gives identical
  files.
- **A failed `assert` is invisible in `.csg`.** `assert(false,"boom"); cube(1);`
  gives exit 0 and an empty file on both versions. `cube(0)` writes
  `cube(size = [0, 0, 0], ...)` with exit 0. A structure check has to read
  stderr (area 1).
- **`.ast`** is the parsed source re-printed (`root_file->dump`,
  `openscad.cc:483`). Expressions are unevaluated (`h = (h / 3)`), so it is not
  useful for geometry.
- **`.term`** printed `No top-level CSG object` for `cube(1);` on both
  binaries (`openscad.cc:488-497`; `buildCSGTree` returned empty on the
  command line). It is unusable as observed. Why is **unverified**.
- **For assertions:** a regex over `.csg` such as
  `cylinder\(.*r1 = 5, r2 = 5` inside a `multmatrix` whose last column is
  `0, 0, 10` works for short, exactly representable values. It breaks on
  6-digit rounding, on a refactor that changes nesting, and on version drift.
  It is good for "this module emits N holes" and "this include emits nothing"
  (empty `.csg`). It is poor for dimensions; prefer `echo` of values (area 2)
  or a measured mesh.

## Q2. `--summary` / `--summary-file`

- **Source:** `src/RenderStatistic.cc` (master da3cfdd2).
  - JSON keys: `StreamVisitor::visit` at lines 343-407, `printCamera` 409-423,
    `printCacheStatistic` 425-435, `printRenderingTime` 437-451.
  - Text log: `LogVisitor` at 224-333.
  - CLI: `openscad.cc:993-997`. Option names are in `RenderStatistic.h:43-48`:
    `cache time camera geometry bounding-box area`, plus `all`.
- **In RC1: yes.** `openscad-2026.11-RC1:src/openscad.cc:978-982`, and
  `RenderStatistic.cc` has no diff between RC1 and master
  (`git diff --stat` lists only `openscad.cc`).
- **In 2021.01: no** (`unrecognised option '--summary'`, exit 1).
- JSON per option, observed on nightly with `-o x.stl --summary <opt> --summary-file -`:

| option | JSON |
| --- | --- |
| `cache` | `cache.geometry_cache{entries,bytes,max_size}`, `cache.cgal_cache{…}` |
| `time` | `time{time:"0:00:00.002",total,milliseconds,seconds,minutes,hours}`, total in ms |
| `camera` | `camera{translation[3],rotation[3],distance,fov}` |
| `geometry`, 3D Manifold | `geometry{dimensions:3,simple,vertices,facets}` (`simple` = `isManifold()`) |
| `geometry`, 3D CGAL | `geometry{dimensions:3,simple,vertices,edges,facets,volumes}` |
| `geometry`, 3D PolySet (e.g. a mixed 2D/3D top level) | `geometry{dimensions:3,convex,triangular,facets}` |
| `geometry`, 2D | `geometry{dimensions:2,convex,contours}` |
| `bounding-box` | **nothing on its own** (`null`); nested as `geometry.bounding_box{min,max,size}` only together with `geometry` (lines 350, 366) |
| `area` | **nothing in JSON** (`null`); text log only, `Area: %.2f` (line 243), 2D only |
| `all` | union of the above |

- **No volume, no area, no component count in JSON.**
  - CGAL `volumes` counts Nef volumes including the outer one: two disjoint
    cubes give `"volumes":3`.
  - Manifold's genus is in the text log only (`Genus: -1` for 2 disjoint
    cubes). It mixes components and handles.
  - The bounding box is full double: `-2.598076209425926`.
- **Cost:** `printAll` runs only in the render branch (`openscad.cc:500-563`).
  `.csg`, `.ast`, `.echo` and `.term` exports skip it (confirmed: no output
  with `-o x.csg --summary all --summary-file -`). It needs a full render plus
  a successful export.
- **Empty result:** `checkAndExport` returns 1 before `printAll`
  (`openscad.cc:541-542`). `cube(0)`, an empty intersection and a failed
  `assert` with no other geometry all give exit 1, `Current top level object is
  empty.`, and **no summary file written**. Its absence means "empty or error",
  not "zero".
- **`--enable lazy-union`:** the root is a `GeometryList`, and
  `StreamVisitor::visit(GeometryList)` is empty (line 339-341), so `geometry`
  is missing. Observed.
- **Mixed 2D/3D:** warnings, the 2D part is dropped, and the PolySet schema is
  used.

## Q3. Mesh exports for measurement

Probe: `translate([1/3, 1e-9, 1234.5678901]) cube(1);`.

| format | 2021.01 | nightly 2026.10.03 / RC1 | master da3cfdd2 | indexed | notes |
| --- | --- | --- | --- | --- | --- |
| ASCII STL | 6 sig (`0.333333 1 1235.57`; `toString` uses `<<`, `export_stl.cc:39-42`) | **shortest round-trip double** (`0.3333333333333333 1.000000001 1235.5678901`) | same (`formatExportVector`, `export.cc:348-371`) | no; vertex strings deduped by exact value (`createSortedPolySet`, `export.cc:373-`) | best stdlib substrate |
| binary STL | float32 | float32 (`write_floats`, `export_stl.cc:61-76`) | float32 | no | welds points within the float32 ULP |
| OFF | 6 sig | 6 sig (`v[i][0] << ...`, RC1 `export_off.cc:53`) | full (`ec3a2e3f` 2026-12-01) | **yes**, plus per-face RGB by default | indices keep topology even when coordinates collapse |
| OBJ | absent (exit 1) | 6 sig | full (`edbc49b3` 2026-11-30) | yes | |
| 3MF | float32 (`z="1234.567808"`) | float32, `decimal-precision` 6 (`--help-export`) | float32 (`export_3mf_v2.cc:157-159`) | yes (zip+XML) | random `p:UUID` every run |
| AMF | 6 sig | removed (exit 1) | removed | yes | |

- **Float32 changes topology:**
  `translate([990,0,0]) cube(10); translate([1000+1e-5,0,0]) cube(10);`
  - ASCII STL: 16 vertices, 2 components, 0 bad edges.
  - Binary STL: 12 vertices, 1 component, **8 bad edges**.
  - OFF on the nightly, welded by coordinate: the same as binary. OFF lists 16
    vertex rows, so components counted by index are still right.
  - The summary JSON on the same run: `vertices:16`, `max x 1010.00001`.
- **Volume:** float32 error in the result is about 6e-5 at 1000 mm, so a
  small-intersection threshold below about 1e-3 mm³ is meaningless on binary
  STL of large parts.
- **Watertightness:** the nightly's ASCII STL is triangulated and deduped.
  Requiring every directed edge to have exactly one opposite flagged all the
  non-manifold cases above (`bad` > 0), and it was 0 for clean solids on all
  engines.
- **Recommendation:** ASCII STL (nightly, RC1 or master), welded by exact
  string. On master only, OFF is also exact and indexed. 2021.01 has no
  lossless text format; its CGAL internals are exact rationals, but every
  export rounds.

## Q4. Empty vs touching vs overlapping

- **Mechanisms with sources:**
  - CGAL input is snapped with `Grid3d<int> grid(grid_resolution)` at
    `GRID_FINE = 2^-20` (`cgalutils.cc:71`, `Grid.h:20` master; `grid.h`
    2021.01). All CGAL output vertices were on the 2^-20 lattice (checked on
    `m3.scad`).
  - The CGAL Nef represents lower-dimensional results (faces, edges, points),
    hence F0 and N0, plus the "may not be a valid 2-manifold" export warning
    (`export_stl.cc:162-165`).
  - Manifold uses doubles with a tolerance of about 1e-12 relative to size.
    Below it a sliver collapses to a face that stays in the output.
- **The verdicts by engine:** see the matrix. Emptiness and exit code
  disagree across engines for every exact-contact row. They also disagree
  within Manifold between exact coincidence (E) and ULP-level coincidence (F0
  or a degenerate shell).
- **Robust primitives** (all verified on cubes, `clr/c3.scad`, gap ∈ {0.499,
  0.5, 0.501}, g = 0.5):

| want | probe | result at gap = g−0.001 / g / g+0.001 | cost (threaded rod/nut, Manifold) |
| --- | --- | --- | --- |
| overlap volume v | `vol(A∩B)` from ASCII STL | exact on Manifold; CGAL inflates by up to area·2^-20 | 0.45 s (CGAL 4.7 s) |
| clear by ≥ g, any direction, conservative | `vol(A ∩ minkowski(B, cube(2g,center=true)))` ≤ tol | V=0.1 / F0 / E on all 3 engines | 27 s (CGAL 76 s, 2021.01 98 s under load) |
| clear by ≥ g, Euclidean | `minkowski(B, sphere(g))` | **E / E / E: misses the 0.499 overlap**, because the sphere is inscribed (`bbox` of `minkowski(..., sphere(1,$fn=16))` reaches 0.98078 = cos 11.25°). Needs `sphere(g/cos(180/$fn))` | 29 s |
| clear by ≥ g along ±axes | `A ∩ union(translate(±g eᵢ) B)` | V=0.1 / F0 or E (backend) / E | 1.2 s (CGAL 14 s); 6 separate intersections 1.9 s |
| touching | `vol(A∩B) ≤ tol` and `vol(A ∩ grow(B, ε)) > tol` | separates touching from both other states | 2 renders |

- **Rules that follow:**
  - Never read exit 1 or "empty" as the measurement. Delete the output file
    before the run: an empty result leaves the previous file in place
    (observed with `c2_*.svg`).
  - Measure volume and compare it to a tolerance that is a stated function of
    contact area and backend.
  - Treat F0 and N0 (exit 0, volume 0) as "touching", not "clear" and not
    "overlap".
- **2D** (nightly and 2021.01, `d2/run2.sh`; `square(10)` and a neighbour):
  - Face or corner contact at D=0 or +1e-9 gives E (exit 1) on both.
  - Overlap −1e-9 gives E on both. −1e-6 gives a non-empty 0.00-area sliver
    on the nightly and E on 2021.01, which collapses anything under 1.5e-5.
  - Union with a 1e-9 gap gives 1 contour on the nightly; 1e-6 gives 2
    contours. 2021.01 merges gaps up to 1e-5.
  - The nightly drops any path that `SimplifyPath` with epsilon 1.1415 units
    reduces below 3 points (`ClipperUtils.cc:196-204`), units being 2^-27 mm.
  - Clearance with `offset(r=0.5,$fn=64)` against a circle 0.5 away: E, so
    touching is empty. At 0.499 a sliver remains. `offset(delta=g)` is
    non-empty at exactly g, so treat delta as ≤.

## Q5. In-language observation

- `import()` as a function: the nightly needs `--enable import-function`, and
  it accepts only `.json`. `.stl` and `.off` give `WARNING: Unsupported file
  extension`, and the value is `undef` (`builtin_functions.cc:1134-1147` RC1,
  `1141-1154` master). It is no longer experimental in RC1 (`e0a27ff88`). It
  returns data, never geometry.
- `object()` needs `--enable object-function` on the nightly and is promoted
  in RC1 (same commit). It is a value container, with no geometry access.
- `textmetrics` and `fontmetrics`: present with no flag on the nightly
  (`ECHO: t = { position = [1.1392, -0.1408]; size = [29.929, 10.208]; ... }`),
  and in RC1 (`builtin_functions.cc:1280,1286`). Absent from 2021.01 (no
  match). Text only.
- `roof` (experimental) builds geometry; it reports nothing.
- **No builtin returns the volume, bbox or vertices of a child.** Measuring
  needs a render plus an outside parser.
- **Reference comparison with `import()` of a mesh** (`symd/`):
  `difference(){include <model.scad>; import("ref.stl");}` and its reverse:

| engine | ref ASCII STL | ref binary STL |
| --- | --- | --- |
| nightly Manifold | E / E (exact) | V=1.19e-5 / 1.32e-5 |
| nightly CGAL | E / F-like 144 tris V=0 | E / 144 tris V=0 |
| 2021.01 | 64 tris V=0 / V=−7.3e-5 | E / 144 tris V=0 |

  This is usable only with a volume tolerance. It costs one render of
  model + reference.

## Q6. Cost model

Wall time, `TIMEFORMAT=%R; time <bin> ... -o out`, sequential unless marked.

| model | `.csg` | render 2021.01 | render nightly CGAL | render nightly Manifold |
| --- | --- | --- | --- | --- |
| empty file (`.echo`) | 0.035 s | | | |
| `simple.scad` (plate, 2 holes, slot) | 0.025-0.043 s | 0.117 s | 0.097 s | 0.048 s |
| `mink.scad` (`minkowski` of the plate with `sphere(1,$fn=16)`) | 0.03 s | 22.1 s | 19.1 s | 0.31 s |
| BOSL2 `threaded_rod(d=10,l=20,pitch=1.5,$fn=48)` | 0.25-0.27 s | 0.98 s | 0.79 s | 0.27 s |
| BOSL2 `screw("M6",length=20,head="socket",thread=true)` | 0.24 s | 1.24 s | 1.00 s | 0.26 s |
| rod ∩ nut (probe P0) | | 5.4 s* | 4.7 s* | 0.45 s |
| rod ∪ nut | | 5.7 s* | 5.2 s* | 1.2 s* |
| rod ∩ minkowski(nut, cube) | | 98 s* | 76 s* | 27 s |
| rod ∩ minkowski(nut, sphere $fn=8) | | 232 s* | 184 s* | 29 s |
| rod ∩ ⋃ 6 shifts of nut | | | 14 s | 1.2 s |

\* 6 jobs in parallel on 12 cores, so contended.

- Including BOSL2 costs about 210 ms per process before any geometry.
- **No cross-process cache.** `GeometryCache` and `CGALCache` are in-process
  singletons (`GeometryCache.h:15`), and `cache.entries` in the summary starts
  from scratch each run. **unverified:** whether any build ships a disk cache;
  the source has none.
- **Several exports share one render:** `-o a.stl -o b.off` takes 0.298 s
  against 0.291 s for `-o a.stl`. So one process can yield ASCII STL for
  measurement and the summary JSON together.
- **What a suite can afford:** on Manifold a part or probe is 0.05 to 1.5 s,
  so hundreds per minute on 12 cores in parallel. `minkowski`-grown probes and
  anything on CGAL are 10 to 200× dearer. Keep minkowski probes few, or use
  axis shifts.

## Q7. 2D specifics

- **Exports:** SVG and DXF both write `<<` default-precision numbers, 6 sig
  (`export_svg.cc:78-81`, `export_dxf.cc:245-290` master;
  `M 0.333333,-1234.57`). There is no exact 2D export on any version.
  **unverified:** whether a 2D object can be exported losslessly another way,
  for example by `linear_extrude(1)` into ASCII STL, which would give area =
  volume. That route is plausible and untested.
- **`--summary area`:** text log only, 2 decimals (`Area: 123.38`); absent
  from JSON. 2D `contours` and `bounding_box` are in JSON.
- **Area by stdlib:** shoelace over SVG paths. Holes have the opposite
  winding, and the SVG y axis is negated. Precision is about 1e-6 relative.
- **2D Boolean precision:** 2021.01 quantizes to 2^-16 (`CLIPPER_SCALE = 1 << 16`,
  `clipper-utils.h:8`). The nightly uses `scaleBitsFromPrecision(8)` = 27 bits,
  2^-27 ≈ 7.45e-9 (`ClipperUtils.cc:125-128`, `ClipperUtils.h:12`).

## Q8. Determinism

- **Run to run, same binary, plain CSG (`m3.scad`, 3 runs each):** ASCII STL,
  binary STL and OFF were byte-identical on 2021.01, nightly CGAL and nightly
  Manifold. 3MF differed every run in `p:UUID` (`det1.3mf` against `det2.3mf`);
  the zip timestamps are fixed at 1980.
- **BOSL2 rod ∪ nut, Manifold, 5 runs:** identical.
- **`minkowski` (`mink.scad`):** Manifold gave 5 different files out of 5
  runs, and also with `--enable predictible-output` (4 of 4 different).
  Triangles ranged 3984 to 4188 and vertices 1990 to 2092. Volume was
  `6308.874985086992` in every run; area varied in the 13th digit. CGAL gave
  1 of 4 different, with the same triangles and the same volume
  `6308.873166218464`. Manifold's minkowski is parallel
  (`manifold-applyops-minkowski.cc:88,215`, `parallelizable_transform`).
  **unverified:** whether it is the cause.
- **Across backends:**
  - `m3.scad` (cube minus cylinder, plus sphere): Manifold V=973.360037071,
    CGAL V=973.360018006. 18 of 90 vertices are equal; the largest coordinate
    difference is 1.6e-6.
  - Minkowski: Manifold 6308.874985, CGAL 6308.873166.
  - A golden mesh or a golden volume is backend-specific. Tolerances for
    cross-backend checks should be about 1e-6 relative at least.
- **`--enable predictible-output` on the 2026.10.03 nightly:** it gates only
  `createSortedPolySet` in the STL, OFF, OBJ, 3MF, WRL and POV exporters
  (`81ade7d3:src/io/export_stl.cc:122-124`, `export_3mf_v2.cc:207`, …).
  - Output changed: `po_Manifold_.stl` ≠ `po_Manifold_P.stl`, with the same
    vertex set and volume.
  - It does not make output identical across backends, does not remove the 3MF
    UUID, and does not stabilise `minkowski`.
  - In RC1 and master the sorting is unconditional and the flag no longer
    exists (`7e0faf102` "Move predictable output out of experimental"; RC1
    `Feature.cc` lists no such feature).
- **Across versions:** every text format differs (precision, ordering). Never
  compare bytes across versions.

## Related finding for area 1

`cube(1); assert(false,"boom");`:

| binary | output | exit |
| --- | --- | --- |
| nightly | `ERROR: Assertion 'false' failed`, and **the cube is exported** | 0 |
| 2021.01 | nothing exported | 1 |

So on the nightly a failed `assert` can leave partial geometry and exit 0. A
geometry check must also gate on stderr `ERROR:` lines.

## Unverified / open

- Why `.term` prints `No top-level CSG object` for `cube(1)` on both binaries.
- Manifold's exact collapse tolerance: observed between 1e-11 and 1e-10 at
  size 10 and above 1e-10 at size 1000. The formula in the Manifold library
  was not read.
- Why CGAL inflates a 1e-11 to 1e-15 overlap to exactly one 2^-20 cell at
  size 10 but collapses it to a face at size 1000. The `Grid3d` keying in
  `Grid.h` was not traced.
- Whether `linear_extrude` into ASCII STL is a lossless 2D area route.
- Whether the `minkowski` nondeterminism also occurs in RC1 and master.
  Only the 2026.10.03 binary was run.
- RC1 and master behaviour was taken from source, not run: the full-precision
  OFF and OBJ, unconditional sorting, and `import(json)` without a flag.
- Contended timings (marked \*) overstate sequential cost.
- The rod ∩ nut overlap of 25.59 mm³ (BOSL2 nut with `$slop=0.1`) was not
  investigated. It was used only as a cost workload.
