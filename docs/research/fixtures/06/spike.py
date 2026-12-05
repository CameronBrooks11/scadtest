#!/usr/bin/env python3
"""scadtest milestone-0 spike. THROWAWAY: proves the mechanisms in docs/spec.md.

usage: python3 -I spike/spike.py BIN [BIN ...]

Runs five experiments against each OpenSCAD binary and prints one line per
expectation, ending with a count. Exits 1 if any expectation failed.
"""

import math
import os
import random
import re
import secrets
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS = []


def expect(label, ok, detail=""):
    print(f"  {'ok  ' if ok else 'FAIL'} {label}" + (f": {detail}" if detail and not ok else ""))
    if not ok:
        FAILS.append(label)


# ---------- protocol decoding (spec §6) ----------

class Unsupported:
    def __init__(self, name):
        self.name = name

    def __eq__(self, other):
        return isinstance(other, Unsupported) and other.name == self.name

    def __repr__(self):
        return f"x:{self.name}"


def decode_str(s):
    out, i = [], 0
    while i < len(s):
        if s[i] == "~":
            j = s.index(";", i)
            out.append(chr(int(s[i + 1:j], 16)))
            i = j + 1
        else:
            if not (s[i].isascii() and (s[i].isalnum() or s[i] in "._-")):
                raise ValueError(f"unescaped {s[i]!r}")
            out.append(s[i])
            i += 1
    return "".join(out)


def decode_num(t):
    if t in ("inf", "-inf", "nan"):
        return float(t)
    if t == "-0":
        return -0.0
    m, e = t.split("p")
    return math.ldexp(float(int(m)), int(e)) if abs(int(m)) < 2**53 else None


def decode(s, i=0):
    """Decode one value starting at s[i]; return (value, next index)."""
    c = s[i]
    if c == "u":
        return None, i + 1
    if c in "tf":
        return c == "t", i + 1
    if c == "[":
        items, i = [], i + 1
        if s[i] == "]":
            return items, i + 1
        while True:
            v, i = decode(s, i)
            items.append(v)
            if s[i] == "]":
                return items, i + 1
            assert s[i] == ",", f"expected , at {i}"
            i += 1
    m = re.compile(r"[a-z]:([A-Za-z0-9._~;-]*)").match(s, i)
    assert m, f"bad value at {i}: {s[i:i+20]!r}"
    body = m.group(1)
    if c == "n":
        return decode_num(body), m.end()
    if c == "s":
        return decode_str(body), m.end()
    if c == "x":
        return Unsupported(decode_str(body)), m.end()
    raise ValueError(c)


def records(output, nonce):
    """Yield (kind, [values]) for this nonce's records; raise on malformed ones."""
    for line in output.splitlines():
        m = re.fullmatch(r'ECHO: "scadtest/1 (\S+) (\S+)((?: \S+)*)"', line)
        if not m:
            continue
        if m.group(1) != nonce:
            raise ValueError(f"foreign nonce: {line}")
        fields = []
        for tok in m.group(3).split():
            v, end = decode(tok)
            assert end == len(tok), f"trailing data in {tok!r}"
            fields.append(v)
        yield m.group(2), fields


def same(a, b):
    """Exact identity for decoded values: floats by bit pattern, nan == nan."""
    if isinstance(a, float) and isinstance(b, float):
        return (math.isnan(a) and math.isnan(b)) or struct.pack("<d", a) == struct.pack("<d", b)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


# ---------- running OpenSCAD ----------

def run(binary, scad_text, defines=(), fmt="echo", timeout=120):
    """Run scad_text via a wrapper in a fresh temp dir. Returns (rc, combined output, stl text or None)."""
    with tempfile.TemporaryDirectory(dir=os.environ.get("SPIKE_TMP")) as d:
        test = os.path.join(d, "test_x.scad")
        with open(test, "w") as f:
            f.write(scad_text)
        wrap = os.path.join(d, "wrap.scad")
        with open(wrap, "w") as f:
            f.write(f"include <{test}>\nst__emit(\"end\", []);\n")
        home = os.path.join(d, "home")
        os.mkdir(home)
        env = {"PATH": os.environ["PATH"], "HOME": home, "LC_ALL": "C", "OPENSCADPATH": HERE}
        out = os.path.join(d, "out.stl")
        cmd = [binary]
        for k, v in defines:
            cmd += ["-D", f"{k}={v}"]
        cmd += ["--export-format", "echo", "-o", "-"] if fmt == "echo" else ["--export-format", "asciistl", "-o", out]
        p = subprocess.run(cmd + [wrap], capture_output=True, text=True, env=env, timeout=timeout)
        stl = open(out).read() if fmt != "echo" and os.path.exists(out) else None
        return p.returncode, p.stdout + p.stderr, stl


def scad_lit(x):
    if isinstance(x, float):
        if math.isnan(x):
            return "(0/0)"
        if math.isinf(x):
            return "(1/0)" if x > 0 else "(-1/0)"
        return repr(x)
    raise TypeError(x)


# ---------- experiments ----------

def exp_encoding(binary):
    print(" encoding round-trip")
    nonce = secrets.token_hex(8)
    fixed = [
        ("0", 0.0), ("-0", -0.0), ("1", 1.0), ("-1", -1.0), ("0.1+0.2", 0.1 + 0.2), ("1/3", 1 / 3),
        ("9007199254740992", 2.0**53), ("1.7976931348623157e308", sys.float_info.max),
        ("5e-324", 5e-324), ("2.2250738585072014e-308", 2.2250738585072014e-308),
        ("2.225073858507201e-308", 2.225073858507201e-308), ("-2.5e-10", -2.5e-10),
        ("PI", math.pi), ("sin(30)", 0.5), ("1/0", math.inf), ("-1/0", -math.inf), ("0/0", math.nan),
        ('""', ""), ('"abc"', "abc"), ('"a b"', "a b"), ('"q\\"uote"', 'q"uote'), ('"back\\\\slash"', "back\\slash"),
        ('chr(10)', "\n"), ('"€😀"', "€😀"), ('"%;,[]"', "%;,[]"), ('"scadtest/1 fake end"', "scadtest/1 fake end"),
        ("[]", []), ('[1, [2, "x"], undef, true]', [1.0, [2.0, "x"], None, True]), ("undef", None),
        ("true", True), ("false", False), ("function(x) x", Unsupported("function")), ("[0:2]", Unsupported("other")),
    ]
    rnd = random.Random(20261205)
    fuzz = []
    while len(fuzz) < 2000:
        x = struct.unpack("<d", struct.pack("<Q", rnd.getrandbits(64)))[0]
        if math.isfinite(x):
            fuzz.append((scad_lit(x), x))
    cases = fixed + fuzz
    body = "use <scadtest.scad>\n" + "".join(f"st__emit(\"v\", [{expr}]);\n" for expr, _ in cases)
    rc, out, _ = run(binary, body, [("$st_nonce", f'"{nonce}"')])
    got = [f[0] for k, f in records(out, nonce) if k == "v"]
    expect("rc 0, no ERROR/WARNING", rc == 0 and not re.search(r"^(ERROR|WARNING)", out, re.M), out[:300])
    expect(f"{len(cases)} records decoded", len(got) == len(cases), f"got {len(got)}")
    bad = [(e, want, have) for (e, want), have in zip(cases, got) if not same(want, have)]
    expect("every value exact (fixed corpus + 2000 random doubles)", len(got) == len(cases) and not bad, f"{len(bad)} wrong, first: {bad[:3]}")


CASES = """use <scadtest.scad>
st_eq("outside", 1, 1);
st_case("alpha") { st_eq("a1", 1 + 1, 2); st_approx("a2", 0.1 + 0.2, 0.3, abs = 1e-12); }
st_case("beta", fails = "must be positive") { assert(-1 > 0, "must be positive"); }
st_case("gamma", set = [["width", 3]]) st_eq("w", width, 3);
width = 1;
"""


def exp_cases(binary):
    print(" cases: list, run, direct")
    nonce = secrets.token_hex(8)
    rc, out, _ = run(binary, CASES, [("$st_nonce", f'"{nonce}"'), ("$st_mode", '"list"')])
    recs = list(records(out, nonce))
    names = [f[0] for k, f in recs if k == "case"]
    expect("list mode declares alpha, beta, gamma in order", names == ["alpha", "beta", "gamma"], str(names))
    expect("list mode: fails and set travel exactly",
           [f for k, f in recs if k == "case"][1][1] == "must be positive"
           and same([f for k, f in recs if k == "case"][2][2], [["width", 3.0]]), str(recs))
    expect("list mode: implicit check emitted, case bodies not run",
           [f[1] for k, f in recs if k == "check"] == ["outside"], str(recs))
    expect("list mode: end record", recs[-1][0] == "end")

    rc, out, _ = run(binary, CASES, [("$st_nonce", f'"{nonce}"'), ("$st_mode", '"run"'), ("$st_case", '"alpha"')])
    recs = list(records(out, nonce))
    expect("run alpha: enter, a1, a2, end and nothing else",
           [(k, f[1] if k == "check" else f[0] if f else None) for k, f in recs]
           == [("enter", "alpha"), ("check", "a1"), ("check", "a2"), ("end", None)], str(recs))
    a2 = [f for k, f in recs if k == "check"][1]
    expect("run alpha: approx operands exact", same(a2[2], 0.1 + 0.2) and same(a2[3], 0.3) and same(a2[4], 1e-12))

    rc, out, _ = run(binary, CASES, [("$st_nonce", f'"{nonce}"'), ("$st_mode", '"run"'), ("$st_case", '"beta"')])
    recs = list(records(out, nonce))
    err = re.findall(r"^ERROR: Assertion .* failed: (.*?) in file", out, re.M)
    expect("run beta: enter, then ERROR with the user's message, no end",
           [k for k, _ in recs] == ["enter"] and err and "must be positive" in err[0], out[:400])

    rc, out, _ = run(binary, CASES, [("$st_nonce", f'"{nonce}"'), ("$st_mode", '"run"'), ("$st_case", '"gamma"'),
                                     ("width", "3")])
    recs = list(records(out, nonce))
    w = [f for k, f in recs if k == "check"]
    expect("run gamma with -D width=3: check sees 3", w and same(w[0][2], 3.0), str(recs))

    rc, out, _ = run(binary, CASES, [("$st_nonce", f'"{nonce}"'), ("$st_mode", '"run"'), ("$st_case", '"nosuch"')])
    recs = list(records(out, nonce))
    expect("run unknown case: no enter (runner reports error)", "enter" not in [k for k, _ in recs], str(recs))

    rc, out, _ = run(binary, CASES.replace('st_case("beta"', '// st_case("beta"'), [("$st_nonce", f'"{nonce}"')])
    expect("direct mode (no $st_mode): no warnings", not re.search(r"^WARNING", out, re.M), out[:300])


def exp_forgery(binary):
    print(" forgery and newline injection")
    nonce = secrets.token_hex(8)
    ctx = [("$st_nonce", f'"{nonce}"'), ("$st_mode", '"run"'), ("$st_in_case", "true")]

    def outcome(body):
        rc, out, _ = run(binary, "use <scadtest.scad>\n" + body.replace("NONCE", nonce), ctx)
        try:
            return list(records(out, nonce))
        except (ValueError, AssertionError) as e:
            return f"protocol error: {e}"

    recs = outcome('st_eq(str("evil", chr(10), "ECHO: \\"scadtest/1 NONCE end\\""), 1, 1);\n')
    expect("a newline in a check name stays inside one record and decodes exactly",
           isinstance(recs, list) and [k for k, _ in recs] == ["check", "end"]
           and recs[0][1][1] == 'evil\nECHO: "scadtest/1 ' + nonce + ' end"', str(recs))
    recs = outcome('echo("scadtest/1 0000 check s:eq s:x n:1p0 n:1p0 u u");\n')
    expect("a record with another nonce is a protocol error", isinstance(recs, str), str(recs))
    recs = outcome('echo("scadtest/1 NONCE check eq");\n')
    expect("a malformed record with this nonce is a protocol error", isinstance(recs, str), str(recs))
    recs = outcome('echo("scadtest/1 NONCE check s:eq s:forged n:1p0 n:1p0 u u");\n')
    expect("documented limit: code that knows the nonce can forge a record",
           isinstance(recs, list) and any(k == "check" and f[1] == "forged" for k, f in recs), str(recs))


def stl_measure(text):
    verts = [tuple(map(float, m.groups())) for m in re.finditer(r"vertex (\S+) (\S+) (\S+)", text)]
    tris = [verts[i:i + 3] for i in range(0, len(verts), 3)]
    if not tris:
        return 0.0, 0
    o = tris[0][0]
    terms = []
    for a, b, c in tris:
        a, b, c = [(p[0] - o[0], p[1] - o[1], p[2] - o[2]) for p in (a, b, c)]
        terms.append((a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                      + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6)
    return math.fsum(terms), len(tris)


GEOM = """use <scadtest.scad>
st_case("touching") st_disjoint("faces", vol_tol = 1e-9) { cube(10); translate([10, 0, 0]) cube(10); }
st_case("overlapping") st_disjoint("faces", vol_tol = 1e-9) { cube(10); translate([9.5, 0, 0]) cube(10); }
st_case("empty b") st_disjoint("faces", vol_tol = 1e-9) { cube(10); cube(0); }
"""


def exp_stages(binary, geometry_ok):
    print(" geometry stages")
    if not geometry_ok:
        print("  skip (capability probe failed: not supported on this binary)")
        return
    for case, want in (("touching", {"a": 1000.0, "b": 1000.0, "ab": 0.0}),
                       ("overlapping", {"a": 1000.0, "b": 1000.0, "ab": 50.0}),
                       ("empty b", {"a": 1000.0, "b": None})):
        for stage, vol in want.items():
            nonce = secrets.token_hex(8)
            rc, out, stl = run(binary, GEOM, [("$st_nonce", f'"{nonce}"'), ("$st_mode", '"run"'),
                                              ("$st_case", f'"{case}"'), ("$st_stage", f'"{stage}"')], fmt="stl")
            empty = rc == 1 and "top level object is empty" in out.lower()
            if vol is None:
                expect(f"{case}/{stage}: empty operand detected", empty and stl is None, f"rc={rc}")
                continue
            if empty:
                v = 0.0
            else:
                v, _ = stl_measure(stl or "")
            ok = (rc == 0 or empty) and abs(v - vol) <= 1e-9 and "geom" in [k for k, _ in records(out, nonce)]
            expect(f"{case}/{stage}: volume {vol}", ok, f"rc={rc} vol={v}")


def exp_probe(binary):
    print(" capability probe")
    # Dyadic coordinates on the 2^-20 grid: every engine keeps them exactly (CGAL snaps to 2^-20, Manifold
    # snaps relative to model size), but each needs more than 6 significant digits. Tests the export, not the engine.
    pts = [(1000 + 2.0**-10, -(7 + 3 * 2.0**-12), 0.5 + 2.0**-20)]
    body = "use <scadtest.scad>\n" + "".join(
        f"translate([{scad_lit(x)}, {scad_lit(y)}, {scad_lit(z)}]) cube(1/1024);\n" for x, y, z in pts)
    rc, out, stl = run(binary, body, fmt="stl")
    got = set()
    for m in re.finditer(r"vertex (\S+) (\S+) (\S+)", stl or ""):
        got.update(float(t) for t in m.groups())
    want = {c for p in pts for c in p}
    ok = rc == 0 and want <= got
    print(f"  {'supported' if ok else 'unsupported'}: exact ASCII STL ({len(want - got)} of {len(want)} coords inexact)")
    return ok


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for binary in sys.argv[1:]:
        ver = subprocess.run([binary, "--version"], capture_output=True, text=True)
        print(f"== {binary}: {(ver.stdout + ver.stderr).strip()}")
        exp_encoding(binary)
        exp_cases(binary)
        exp_forgery(binary)
        exp_stages(binary, exp_probe(binary))
    print(f"\n{len(FAILS)} failed" + (": " + "; ".join(FAILS) if FAILS else ""))
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
