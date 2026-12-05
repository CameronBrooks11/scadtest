GAP = 0.5; G = 0.5; P = 1;
module A() cube(10);
module B() translate([10+GAP,0,0]) cube(10);
if (P == 1) intersection() { A(); minkowski() { B(); cube(2*G, center=true); } }
if (P == 2) intersection() { A(); minkowski() { B(); sphere(G, $fn=16); } }
if (P == 3) intersection() { A(); translate([-G,0,0]) B(); }
