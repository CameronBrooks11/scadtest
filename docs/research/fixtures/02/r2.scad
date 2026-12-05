module rec(n) { if (n > 0) rec(n-1); else echo("bottom"); }
rec(100000);
echo("after");
