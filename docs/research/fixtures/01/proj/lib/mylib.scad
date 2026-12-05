include <helper.scad>
echo("lib-top-level");
libvar = 42;
function lf() = helper() + 1;
module lm() { cube(1); }
cube(5);
