OP = 0; KIND = 0; D = 0;
off = KIND == 0 ? [10+D,0] : [10+D,10+D];
module A() square(10);
module B() translate(off) square(10);
if (OP == 0) intersection() { A(); B(); } else union() { A(); B(); }
