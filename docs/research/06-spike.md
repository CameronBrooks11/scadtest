# 06: Milestone-0 spike results

Date: 2026-12-05.

- **Binaries:** `openscad-stable` (2021.01) and `openscad` (2026.10.03).
- **Code:** `fixtures/06/scadtest.scad` and `fixtures/06/spike.py`. Both are throwaway:
  they prove the mechanisms, and v1 is written from the spec, not from them.
- **To re-run:** `SPIKE_TMP=<dir> python3 -I fixtures/06/spike.py openscad-stable openscad`.
  The final run printed `0 failed` on both binaries.

## Proven on both binaries

| Spec item | Result |
| --- | --- |
| Exact number encoding (§6) | 2033 values decoded bit-exact on both binaries: a fixed corpus (`0`, `-0`, `0.1+0.2`, `1/3`, 2^53, `max`, `5e-324`, the smallest normal, the largest subnormal, `PI`, `sin(30)`, `±inf`, `nan`) plus 2000 random finite doubles from seeded random bit patterns. |
| String encoding | Exact for `""`, spaces, `"`, `\`, newline, `€`, `😀` (a code point above U+FFFF), `~;,[]`, and text that imitates a record. |
| Other values | Lists, nested lists, `undef` and booleans are exact. A function encodes as `x:function`, a range as `x:other`. |
| The checks can fail | Two deliberate breaks of the encoder were caught. An exponent off by one gave 992 wrong values. Losing the sign of `-0` gave exactly 1 wrong value, `-0`. |
| `st_case` list mode | Declares the cases in source order. `fails` and `set` travel exactly. Case bodies don't run; checks outside any case are emitted. The `end` record prints. |
| `st_case` run mode | The selected case emits `enter`, then its checks, then `end`. Nothing else is emitted. An unknown case name gives no `enter`. |
| Expected failure | `enter`, then `ERROR: Assertion … failed: "must be positive"`, and no `end`. |
| `-D` into a case | `-D width=3` overrides the file's `width = 1`, and the check sees 3. |
| Direct mode (no `$st_mode`, as when opened in the GUI) | No warnings. `is_undef($st_mode)` tests an unset `$` variable quietly on both binaries; reading one directly warns `Ignoring unknown variable`. |
| `$` variables reach children | A `$st_in_case` set in `st_case`'s body is seen by its children on both binaries. |
| Forgery | A newline in a check name stays inside one record. A line with another nonce is a protocol error, and so is a malformed line with this nonce. **Limit, documented:** code that knows the nonce can forge a record. |

## Proven on 2026.10.03 only (geometry)

| Spec item | Result |
| --- | --- |
| Capability probe (§8) | Supported on 2026.10.03, with both Manifold and CGAL. **Unsupported on 2021.01:** all 3 coordinates came back inexact, because 2021.01 exports 6 significant digits. |
| Stages `a`, `b`, `ab` for `st_disjoint` | Touching cubes: volumes 1000, 1000 and **0**. Cubes overlapping by 0.5 mm: 1000, 1000 and 50. With `cube(0)` as B: stage `b` is detected as empty (exit 1, "top level object is empty", no file written). |

## Corrections the spike forced

1. **`%` must never appear in output, so the escape character is now `~`.**
   - On 2021.01, `echo` of a string containing `%` followed by a digit aborts
     the process with exit 134. The cause is
     `boost::wrapexcept<boost::io::bad_format_string>`.
   - Fixtures that crash: `echo("a%20;b")`, `echo("%1")`, `echo("%1%")`.
   - Fixtures that are fine: `echo("a%b")`, `echo("100%")`, `echo("a%%b")`,
     `echo(a="%d")`, and `"50%"` as an assert message.
   - The protocol escapes every code point outside `[A-Za-z0-9._-]` as
     `~<hex>;`, so a user's `%` is escaped as well.
   - A user's own `echo("%1")` still crashes 2021.01. Verdict row 2 reports
     that as `error`.
2. **The record prefix and the kind are written unescaped.** The first version
   escaped the `/` in `scadtest/1`, and the decoder then found **zero**
   records. My own round-trip check passed on those zero records. That is the
   vacuous-pass class this project exists to prevent. The check now requires
   the full count, and every "all items OK" assertion in v1 must also assert
   how many items there were.
3. **The capability probe tests the export, not the engine.** The first probe
   used `0.1+0.2` and `123456.789`, and failed on the nightly because the
   engines themselves move vertices:
   - **CGAL** (via `--backend CGAL`) snaps every coordinate to a 2^-20 grid,
     so `0.30000000000000004` becomes `0.2999992370605469`.
   - **Manifold** kept a lone cube exact. With a second cube far away in the
     same model, it moved `123456.789` to `123456.7889995575` and snapped
     `1e-7` and `9.3e-10` to `0`. Its tolerance scales with the size of the
     whole model.

   The probe now uses dyadic coordinates on the 2^-20 grid that need more
   than 6 significant digits: `1000 + 2^-10`, `-(7 + 3·2^-12)`,
   `0.5 + 2^-20`. Both engines keep these exactly, so only a lossy export
   can fail the probe.

   For the spec, this means measurement is exact *serialisation of an
   engine's approximate output*. Geometry tolerances must be at least the
   engine's snap: 2^-20 ≈ 9.5e-7 mm in coordinates on CGAL, and on Manifold
   something that grows with the model's size. The default tolerances in
   milestone 2 have to be derived from this, per backend.

## 2026.11-RC1 (added after milestone 1)

- **Binary:** `OpenSCAD-2026.11-RC1-x86_64.AppImage` from `files.openscad.org/rc/`,
  sha256 `da0af79fc39b76f6e754c91b9a361d2b91658ea5af4d938e23e060368ec929e3`
  (checked against the published `.sha256`), run extracted. It reports
  `OpenSCAD version 2026.11-RC1`.
- **The spike passed with `0 failed`:** encoding round-trip (2033 values),
  cases, forgery, the capability probe (supported, 0 of 3 coordinates inexact)
  and every geometry stage.
- **The milestone-1 suite passed** on 2021.01, 2026.10.03 and 2026.11-RC1:
  65 tests, none skipped.

## Not covered by the spike, carried into milestones 1–3

- The `.ast` check of `set` names across `include` chains: only the single
  level verified earlier.
- `st_measure`, `st_overlap`, `st_clearance`, and the stray-geometry render.
- `-j`, timeouts, and the human and JSON reports.
- Windows.
