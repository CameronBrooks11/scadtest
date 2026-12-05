echo("start");
cube(1);
echo("mid");
assert(false, "boom-top-after");
echo("after-assert");
translate([3,0,0]) cube(1);
echo("end");
