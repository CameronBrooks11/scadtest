echo(fn=$fn, fa=$fa, fs=$fs, preview=$preview, t=$t, vpr=$vpr, vpt=$vpt, vpd=$vpd, vpf=$vpf, children=$children, pm=$parent_modules);
echo(ver=version(), vn=version_num());
module inner() { echo(inner_pm=$parent_modules, p0=parent_module(0), p1=parent_module(1), ch=$children, fn=$fn, myvar=$myvar); }
module outer() { $myvar = "set-by-outer"; inner(); children(); echo(outer_children=$children); }
outer($fn=12) { cube(1); sphere(1); }
module probe() { for (i=[0:$children-1]) children(i); }
probe() { echo("child0 runs"); echo("child1 runs"); }
module noop() { echo("noop called with", $children); }
noop() echo("never evaluated?");
