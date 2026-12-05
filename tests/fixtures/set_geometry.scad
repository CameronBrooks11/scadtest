// What lies outside the cases can depend on a set value.
use <scadtest.scad>
show = false;
size = 10;
if (show) translate([20, 0, 0]) cube(1);
st_case("sized by set", set = [["size", 4]]) st_measure("cube", volume = 64, vol_tol = 1e-9) cube(size);
st_case("stray only with set", set = [["show", true]]) st_render("cube") cube(size);
st_case("plain") st_render("cube") cube(size);
