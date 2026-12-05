module m(v) { assert(is_num(v)); echo("m ok", v); }
echo("start");
m(1);
m("s");
echo("after");
