// OP: 0 intersection, 1 union, 2 difference A-B
// KIND: 0 face, 1 edge, 2 point
OP = 0; KIND = 0; D = 0; ROT = 0;
off = KIND == 0 ? [10+D,0,0] : KIND == 1 ? [10+D,10+D,0] : [10+D,10+D,10+D];
module A() cube(10);
module B() translate(off) cube(10);
rotate([0,0,ROT]) {
  if (OP == 0) intersection() { A(); B(); }
  else if (OP == 1) union() { A(); B(); }
  else difference() { A(); B(); }
}
