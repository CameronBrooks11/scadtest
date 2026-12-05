include <lib.scad>
callervar = "caller";
$tol = 0.5;
echo(fn = libfn(), dollar = readsdollar(), caller = readscaller(), helper = helper());
echo(visible_const = libconst);
libmod();
