// One case per geometry check outcome (docs/spec.md §5, §9). The expected verdict of each case
// is in tests/test_selftest.py.
use <scadtest.scad>

st_case("renders") st_render("cube") cube(10);
st_case("renders nothing") st_render("empty") cube(0);
st_case("measures a cube")
    st_measure("cube", volume = 1000, vol_tol = 1e-9, size = [10, 10, 10], len_tol = 1e-9, shells = 1) cube(10);
st_case("wrong size") st_measure("cube", size = [10, 10, 11], len_tol = 0.01) cube(10);
st_case("volume without a tolerance") st_measure("cube", volume = 1000) cube(10);
st_case("measures nothing") st_measure("cube", closed = false) cube(10);
st_case("a sealed cavity is two shells")
    st_measure("hollow", shells = 2) difference() { cube(10, center = true); cube(5, center = true); }
st_case("two separate cubes are two shells")
    st_measure("pair", shells = 2) { cube(1); translate([3, 0, 0]) cube(1); }
st_case("disjoint, apart") st_disjoint("apart", vol_tol = 1e-9) { cube(10); translate([11, 0, 0]) cube(10); }
st_case("disjoint, touching") st_disjoint("touching", vol_tol = 1e-9) { cube(10); translate([10, 0, 0]) cube(10); }
st_case("disjoint, overlapping") st_disjoint("overlapping", vol_tol = 1e-9) { cube(10); translate([9.5, 0, 0]) cube(10); }
st_case("overlap, touching") st_overlap("touching", min_volume = 1e-6) { cube(10); translate([10, 0, 0]) cube(10); }
st_case("overlap, overlapping") st_overlap("overlapping", min_volume = 49) { cube(10); translate([9.5, 0, 0]) cube(10); }
st_case("overlap needs a positive volume") st_overlap("zero", min_volume = 0) { cube(1); cube(1); }
st_case("empty part") st_disjoint("empty b", vol_tol = 1e-9) { cube(10); cube(0); }
st_case("clearance met") st_clearance("gap 1", gap = 0.5, vol_tol = 1e-9) { cube(10); translate([11, 0, 0]) cube(10); }
st_case("clearance not met") st_clearance("gap 1", gap = 2, vol_tol = 1e-9) { cube(10); translate([11, 0, 0]) cube(10); }
st_case("disjoint needs two parts") st_disjoint("one", vol_tol = 0) cube(1);
st_case("two geometry checks") { st_render("a") cube(1); st_render("b") cube(2); }
st_case("values and geometry") { st_eq("sum", 1 + 1, 2); st_render("cube") cube(1); }
st_case("assert after geometry") { st_render("cube") cube(1); assert(false, "late"); }
