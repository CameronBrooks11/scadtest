#!/usr/bin/env python3
"""Measure an ASCII or binary STL, or an OFF: volume, area, bbox, components."""
import json
import struct
import sys
from fractions import Fraction


def read_stl(path):
    data = open(path, "rb").read()
    if data[:5] == b"solid" and b"facet" in data[:400]:
        tris = []
        cur = []
        for line in data.decode().splitlines():
            w = line.split()
            if w and w[0] == "vertex":
                cur.append(tuple(float(x) for x in w[1:4]))
                if len(cur) == 3:
                    tris.append(tuple(cur))
                    cur = []
        return tris, "ascii"
    n = struct.unpack_from("<I", data, 80)[0]
    tris = []
    for i in range(n):
        f = struct.unpack_from("<12f", data, 84 + 50 * i)
        tris.append((f[3:6], f[6:9], f[9:12]))
    return tris, "binary"


def read_off(path):
    lines = [l.split() for l in open(path) if l.strip() and not l.startswith("#")]
    assert lines[0][0] == "OFF"
    nv, nf = int(lines[1][0]), int(lines[1][1])
    verts = [tuple(float(x) for x in l[:3]) for l in lines[2:2 + nv]]
    tris = []
    for l in lines[2 + nv:2 + nv + nf]:
        k = int(l[0])
        idx = [int(x) for x in l[1:1 + k]]  # trailing colour fields ignored
        for j in range(1, k - 1):
            tris.append((verts[idx[0]], verts[idx[j]], verts[idx[j + 1]]))
    return tris, "off"


def measure(tris):
    vol = 0.0
    area = 0.0
    for a, b, c in tris:
        vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
        u = [b[i] - a[i] for i in range(3)]
        v = [c[i] - a[i] for i in range(3)]
        cx = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        area += 0.5 * (cx[0] ** 2 + cx[1] ** 2 + cx[2] ** 2) ** 0.5
    # exact volume with rationals (float inputs are exact binary fractions)
    evol = Fraction(0)
    for a, b, c in tris:
        a = [Fraction(x) for x in a]
        b = [Fraction(x) for x in b]
        c = [Fraction(x) for x in c]
        evol += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                 + a[2] * (b[0] * c[1] - b[1] * c[0]))
    evol /= 6
    # components: vertex-sharing and edge-sharing
    vid = {}
    for t in tris:
        for p in t:
            vid.setdefault(p, len(vid))
    par = list(range(len(tris)))

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x

    def comps(keyfn):
        nonlocal par
        par = list(range(len(tris)))
        first = {}
        for i, t in enumerate(tris):
            for k in keyfn(t):
                if k in first:
                    ra, rb = find(i), find(first[k])
                    if ra != rb:
                        par[ra] = rb
                else:
                    first[k] = i
        return len({find(i) for i in range(len(tris))})

    vcomp = comps(lambda t: [vid[p] for p in t])
    edges = {}
    for t in tris:
        ids = [vid[p] for p in t]
        for i in range(3):
            e = (ids[i], ids[(i + 1) % 3])
            edges[e] = edges.get(e, 0) + 1
    ecomp = comps(lambda t: [frozenset((vid[t[i]], vid[t[(i + 1) % 3]])) for i in range(3)])
    # closed & oriented: every directed edge has exactly one opposite
    bad = sum(1 for (a, b), n in edges.items() if n != 1 or edges.get((b, a), 0) != 1)
    lo = [min(p[i] for t in tris for p in t) for i in range(3)] if tris else None
    hi = [max(p[i] for t in tris for p in t) for i in range(3)] if tris else None
    return {
        "tris": len(tris), "verts": len(vid), "volume": vol, "volume_exact": float(evol),
        "area": area, "vcomp": vcomp, "ecomp": ecomp, "bad_edges": bad, "min": lo, "max": hi,
    }


if __name__ == "__main__":
    path = sys.argv[1]
    tris, kind = read_off(path) if path.endswith(".off") else read_stl(path)
    r = measure(tris)
    r["kind"] = kind
    print(json.dumps(r))
