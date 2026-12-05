module rm(n) { rm(n + 1); }
echo("start");
cube(1);
rm(0);
echo("end");
