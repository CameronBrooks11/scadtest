echo("lib top-level echo runs");
libconst = 42;
side = echo("lib assignment evaluated") 7;
function libfn() = libconst;
function readsdollar() = $tol;
function readscaller() = callervar;
function helper() = "lib-helper";
module libmod() { echo("libmod", libconst, $tol); }
cube(libconst);
