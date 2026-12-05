// set= overrides top-level variables of the test file and of the files it includes.
use <scadtest.scad>
use <set_parts/lib.scad>
include <set_parts/params.scad>

width = 1;
label = "plain";
flag = false;
items = [1, 2];
tiny = 0;
skip = false;
shared = 1; // also assigned by set_parts/lib.scad

function area() = width * depth;

st_case("defaults") { st_eq("width", width, 1); st_eq("area", area(), 2); st_eq("tag", tag, "inner"); }
st_case("overrides", set = [["width", 3]]) { st_eq("width", width, 3); st_eq("area", area(), 6); }
st_case("through includes", set = [["depth", 10], ["tag", "outer"]]) {
    st_eq("area", area(), 10);
    st_eq("tag", tag, "outer");
}
st_case("exact values", set = [
    ["tiny", 0.1 + 0.2],
    ["label", "a b\"c\\d\ne,[f]~%1;€"],
    ["flag", true],
    ["items", [undef, [-0.0, 1e-300, 5e-324], 1 / 0, 0 / 0, []]],
]) {
    st_eq("tiny", tiny, 0.30000000000000004);
    st_eq("label", label, "a b\"c\\d\ne,[f]~%1;€");
    st_eq("flag", flag, true);
    st_eq("items", [items[0], items[1], items[2], items[4]], [undef, [0, 1e-300, 5e-324], 1 / 0, []]);
    st_true("negative zero", 1 / items[1][0] < 0);
    st_true("nan", items[3] != items[3]);
}
st_case("empty set", set = []) st_eq("width", width, 1);
st_case("unknown name", set = [["widht", 3]]) st_eq("width", width, 3);
st_case("name only a used library assigns", set = [["libvar", 5]]) st_eq("lib", libvar(), 5);
st_case("used library, also assigned here", set = [["shared", 5]]) st_eq("lib", shared(), 5);
st_case("reserved name", set = [["$st_case", "x"]]) st_eq("width", width, 1);
st_case("function value", set = [["width", function(x) x]]) st_eq("width", width, 1);
st_case("not pairs", set = ["width", 3]) st_eq("width", width, 3);
st_case("name twice", set = [["width", 1], ["width", 2]]) st_eq("width", width, 2);
if (!skip) st_case("set removes its own case", set = [["skip", true]]) st_eq("x", 1, 1);
