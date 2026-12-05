import os, subprocess, sys

D = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(D, "work")
os.makedirs(W, exist_ok=True)
cases = {
    "empty": 'intersection(){cube(1); translate([2,0,0]) cube(1);}\n',
    "touch": 'intersection(){cube(1); translate([1,0,0]) cube(1);}\n',
    "assertcube": 'cube(1);\nassert(false, "boom");\n',
    "assertonly": 'assert(false, "boom");\n',
    "revrange": 'for (i=[0:-1]) echo(i);\ncube(1);\n',
    "echoempty": 'cube(1);\necho("this is empty");\n',
    "unknown": 'cube(1);\nfoo();\n',
    "undefvar": 'cube(1);\necho(zz + 1);\n',
    "rex": 'for(i=[0:9]) rotate_extrude() translate([-1,0]) square(2);\ncube(1);\n',
    "twocubes": 'cube(1); translate([3,0,0]) cube(1);\n',
}
for name, src in cases.items():
    scad = os.path.join(W, name + ".scad")
    open(scad, "w").write(src)
    for flags, out in ((["--hardwarnings"], "o.stl"), ([], "o.stl"), (["--hardwarnings"], "o.csg"), (["--hardwarnings", "--export-format", "echo"], "o.echo")):
        o = os.path.join(W, out)
        if os.path.exists(o):
            os.remove(o)
        r = subprocess.run(["openscad", *flags, "-o", o, scad], capture_output=True, text=True)
        keep = [l for l in r.stderr.splitlines() if l.split(":")[0] in ("WARNING", "ERROR", "ECHO", "DEPRECATED", "TRACE") or "empty" in l.lower()]
        size = os.path.getsize(o) if os.path.exists(o) else None
        head = open(o, "rb").read(12) if size else b""
        fil = ""
        if out == "o.echo" and size:
            fil = " FILE:" + open(o).read().replace("\n", " | ")[:160]
        print(f"{name:11} {' '.join(flags):40} {out:6} rc={r.returncode} size={size} head={head!r} :: {' || '.join(keep)[:220]}{fil}")
