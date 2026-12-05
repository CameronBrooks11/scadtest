// A file with no st_case is one implicit case.
use <scadtest.scad>

st_eq("integer", 2 + 2, 4);
st_eq("vector", [1, [2, "x"], undef, true], [1, [2, "x"], undef, true]);
st_approx("float sum", 0.1 + 0.2, 0.3, abs = 1e-12);
st_approx("relative", 1000.001, 1000, rel = 1e-5);
st_true("comparison", 3 > 2);
st_eq("unicode", "€😀", "€😀");
