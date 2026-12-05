echo("top1");
if (true) { echo("child scope"); assert(false, "inner"); echo("child after"); }
echo("top2");
cube(1);
