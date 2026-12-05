import os, struct, subprocess

D = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(D, "work")


def solids(path):  # verbatim logic of battpack-scad tests/test_battpack.py:66-99
    data = open(path, "rb").read()
    (n,) = struct.unpack_from("<I", data, 80)
    tris = [struct.unpack_from("<9f", data, 84 + i * 50 + 12) for i in range(n)]
    parent = {}

    def find(v):
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v

    for a in tris:
        corners = [a[0:3], a[3:6], a[6:9]]
        for c in corners:
            parent.setdefault(c, c)
        root = find(corners[0])
        for c in corners[1:]:
            parent[find(c)] = root
    return len({find(v) for v in parent})


def render(src, fmt):
    scad = os.path.join(W, "p3.scad")
    open(scad, "w").write(src)
    out = os.path.join(W, "p3.stl")
    cmd = ["openscad", "-o", out, scad] if fmt is None else ["openscad", "--export-format", fmt, "-o", out, scad]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return out, r


for label, src in [("two separate cubes", "cube(1); translate([3,0,0]) cube(1);"),
                   ("cubes sharing an edge", "cube(1); translate([1,1,0]) cube(1);"),
                   ("cubes sharing a vertex", "cube(1); translate([1,1,1]) cube(1);"),
                   ("cubes sharing a face", "cube(1); translate([1,0,0]) cube(1);")]:
    out, r = render(src, "binstl")
    print(f"binstl {label}: rc={r.returncode} solids={solids(out)}")
out, r = render("cube(1); translate([3,0,0]) cube(1);", None)
print("default -o x.stl head:", open(out, "rb").read(20))
try:
    print("binary parser on ASCII STL ->", solids(out))
except Exception as e:
    print("binary parser on ASCII STL raised", type(e).__name__, e)
