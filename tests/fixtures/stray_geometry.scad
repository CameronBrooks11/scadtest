// Top-level geometry would leak into every stage of every geometry check.
use <scadtest.scad>
cube(1);
st_case("renders") st_render("cube") cube(10);
