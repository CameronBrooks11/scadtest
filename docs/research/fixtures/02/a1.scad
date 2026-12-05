echo("before");
x = 3;
assert(x == 3, "ok");
assert(x > 5, str("x too small: ", x));
echo("after");
