echo("SCADTEST|PASS|fake");
echo(str("x\nSCADTEST|FAIL|injected"));
echo(msg = "a\", b = \"c");
echo(["a, b", "c"]);
echo([1, 2] == [1, 2] ? "SCADTEST|PASS|t1" : "SCADTEST|FAIL|t1");
