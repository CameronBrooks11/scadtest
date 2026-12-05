function f() = assert(false, "boom-function") 1;
echo("start");
square(1);
echo(f());
echo("after-f");
translate([3,0,0]) square(1);
echo("end");
