include <BOSL2/std.scad>
include <BOSL2/threading.scad>
P = 0; G = 0.05;
module A() threaded_rod(d=10, l=20, pitch=1.5, $fn=48);
module B() threaded_nut(nutwidth=16, id=10, h=8, pitch=1.5, $slop=0.1, $fn=48);
if (P == 0) intersection() { A(); B(); }
if (P == 1) intersection() { A(); minkowski() { B(); sphere(G, $fn=8); } }
if (P == 2) intersection() { A(); minkowski() { B(); cube(2*G, center=true); } }
if (P == 3) union() { A(); B(); }
dirs = [[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]];
if (P == 4) intersection() { A(); union() for (v = dirs) translate(G*v) B(); }
if (P == 5) for (v = dirs) intersection() { A(); translate(G*v) B(); }
