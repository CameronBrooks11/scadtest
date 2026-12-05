GAP = 0.5; G = 0.5; P = 1;
module A() square(10);
module B() translate([10+GAP+3,5]) circle(r=3, $fn=64);
if (P == 1) intersection() { A(); offset(r=G, $fn=64) B(); }
if (P == 2) intersection() { A(); offset(delta=G) B(); }
if (P == 3) intersection() { A(); B(); }
