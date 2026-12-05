echo("start");
for (i = [0:2]) { echo(i=i); assert(i < 1, str("loop-", i)); }
echo("end");
