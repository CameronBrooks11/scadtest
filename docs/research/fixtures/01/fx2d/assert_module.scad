module m() { echo("in-m"); assert(false, "boom-module"); echo("in-m-after"); }
echo("start");
square(1);
m();
echo("after-m");
translate([3,0,0]) square(1);
echo("end");
