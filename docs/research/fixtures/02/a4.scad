l = [for (i=[0:3]) let(k = assert(i < 2, str("i=", i)) i) k];
echo(l);
echo("after");
