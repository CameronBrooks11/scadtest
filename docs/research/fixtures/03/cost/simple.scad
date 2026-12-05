difference() { cube([40,20,5]); for (x=[5,35]) translate([x,10,-1]) cylinder(d=4,h=7,$fn=32); translate([20,10,2]) cube([10,30,10],center=true); }
