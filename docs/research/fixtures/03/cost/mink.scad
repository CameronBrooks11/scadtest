minkowski() { difference() { cube([40,20,5]); for (x=[5,35]) translate([x,10,-1]) cylinder(d=4,h=7,$fn=32); } sphere(1,$fn=16); }
