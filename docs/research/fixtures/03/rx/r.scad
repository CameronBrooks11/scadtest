CASE = 1; OP = 0;
module A() {
  if (CASE == 1) rotate([0,0,30]) cube(10);
  if (CASE == 2) difference() { cube([20,20,10], center=true); cylinder(r=5, h=20, center=true, $fn=48); }
  if (CASE == 3) scale(1.1) cube(10);
  if (CASE == 4) rotate([0,0,37]) cube(10);
  if (CASE == 5) cylinder(r=5, h=10, $fn=64);
}
module B() {
  if (CASE == 1) rotate([0,0,30]) translate([10,0,0]) cube(10);
  if (CASE == 2) cylinder(r=5, h=10, center=true, $fn=48);
  if (CASE == 3) translate([11,0,0]) scale(1.1) cube(10);
  if (CASE == 4) translate([10*cos(37), 10*sin(37), 0]) rotate([0,0,37]) cube(10);
  if (CASE == 5) translate([10,0,0]) cylinder(r=5, h=10, $fn=64);
}
if (OP == 0) intersection() { A(); B(); }
else union() { A(); B(); }
