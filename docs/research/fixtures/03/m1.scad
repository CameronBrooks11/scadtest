module part(h=10) { translate([0,0,h]) rotate([0,0,45]) cylinder(r=5, h=h/3, $fn=32); }
x = 1/3;
part();
translate([x, 0.1, 1e-7]) cube([2,3,4], center=true);
color("red") scale(2) sphere(1);
for (i=[0:1]) translate([i*20,0,0]) square(1);
