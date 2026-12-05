include <../BOSL2/std.scad>
module test_x() {
  assert_approx([1,2.0001],[1,2]);
  assert_approx(1.00001, 1, 1e-3);
}
test_x();
