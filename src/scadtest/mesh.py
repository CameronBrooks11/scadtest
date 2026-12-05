"""Measuring an ASCII STL export (docs/spec.md §8).

OpenSCAD writes each vertex of an ASCII STL as shortest round-trip doubles and writes equal
vertices with equal text (research/03 §3), so vertices are welded by their exact text. The
measures are of the engine's output: exact serialisation of approximate geometry.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

Vertex = tuple[float, float, float]


class MeshError(ValueError):
    """An STL file that cannot be read as triangles."""


@dataclass(frozen=True)
class Measures:
    triangles: int
    volume: float
    size: tuple[float, float, float]  # bounding-box extent; (0, 0, 0) when empty
    bbox_min: Vertex | None
    bbox_max: Vertex | None
    shells: int  # sets of triangles joined through shared edges
    closed: bool  # every directed edge has exactly one opposite edge

    @property
    def empty(self) -> bool:
        return self.triangles == 0


EMPTY = Measures(0, 0.0, (0.0, 0.0, 0.0), None, None, 0, True)


def parse_ascii_stl(text: str) -> list[tuple[str, str, str]]:
    """Triangles as triples of vertex keys; a key is the vertex's text, "x y z"."""
    triangles: list[tuple[str, str, str]] = []
    corners: list[str] = []
    saw_solid = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        word, _, rest = line.partition(" ")
        if word == "solid":
            saw_solid = True
        elif word == "vertex":
            parts = rest.split()
            if len(parts) != 3:
                raise MeshError(f"bad vertex line {raw!r}")
            corners.append(" ".join(parts))
        elif word == "endloop":
            if len(corners) != 3:
                raise MeshError(f"a facet with {len(corners)} vertices")
            triangles.append((corners[0], corners[1], corners[2]))
            corners = []
        elif word not in ("facet", "outer", "endfacet", "endsolid"):
            raise MeshError(f"unexpected line {raw!r}")
    if not saw_solid:
        raise MeshError("not an ASCII STL file")
    if corners:
        raise MeshError("a facet without endloop")
    return triangles


def _vertex(key: str) -> Vertex:
    x, y, z = key.split()
    try:
        v = (float(x), float(y), float(z))
    except ValueError as e:
        raise MeshError(f"bad vertex {key!r}") from e
    if not all(math.isfinite(c) for c in v):
        raise MeshError(f"non-finite vertex {key!r}")
    return v


def measure(text: str) -> Measures:
    triangles = parse_ascii_stl(text)
    if not triangles:
        return EMPTY
    coords = {k: _vertex(k) for tri in triangles for k in tri}

    # Volume: signed tetrahedra against the first vertex, which keeps the terms small.
    ox, oy, oz = coords[triangles[0][0]]
    terms = []
    for a, b, c in triangles:
        ax, ay, az = (p - q for p, q in zip(coords[a], (ox, oy, oz), strict=True))
        bx, by, bz = (p - q for p, q in zip(coords[b], (ox, oy, oz), strict=True))
        cx, cy, cz = (p - q for p, q in zip(coords[c], (ox, oy, oz), strict=True))
        terms.append(ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx))
    volume = math.fsum(terms) / 6

    xs, ys, zs = zip(*coords.values(), strict=True)
    lo, hi = (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))

    # Closed: each directed edge appears once and its reverse appears once.
    directed: dict[tuple[str, str], int] = {}
    for a, b, c in triangles:
        for e in ((a, b), (b, c), (c, a)):
            directed[e] = directed.get(e, 0) + 1
    closed = all(n == 1 and directed.get((e[1], e[0])) == 1 for e, n in directed.items())

    # Shells: triangles joined through a shared (undirected) edge.
    parent = list(range(len(triangles)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    first: dict[frozenset[str], int] = {}
    for i, (a, b, c) in enumerate(triangles):
        for e in (frozenset((a, b)), frozenset((b, c)), frozenset((c, a))):
            j = first.setdefault(e, i)
            if j != i:
                parent[find(i)] = find(j)
    shells = len({find(i) for i in range(len(triangles))})

    size = (hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])
    return Measures(len(triangles), volume, size, lo, hi, shells, closed)
