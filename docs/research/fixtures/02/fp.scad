// prototype: exact decimal rendering of a double as "<int mantissa>p<binary exponent>"
function _norm(x, e=0) = x >= 9007199254740992 ? _norm(x/2, e+1) : x < 4503599627370496 ? _norm(x*2, e-1) : [x, e];
function _digits(m, acc=[]) = m < 10 ? concat([m], acc) : _digits((m - m % 10) / 10, concat([m % 10], acc));
function _istr(m) = chr([for (d = _digits(m)) 48 + d]);
function exact(x) =
  x != x ? "nan" : x == 1/0 ? "inf" : x == -1/0 ? "-inf" :
  x == 0 ? (1/x < 0 ? "-0" : "0") :
  let(s = x < 0 ? "-" : "", n = _norm(abs(x))) str(s, _istr(n[0]), "p", n[1]);
echo(exact(0.1+0.2), exact(0.3), exact(1/3), exact(-0), exact(0), exact(5e-324), exact(1.7976931348623157e308), exact(version_num()), exact(PI));
echo(exact(0.1+0.2) == exact(0.3));
function esc(s) = chr([for (c = s) each (c == "\"" ? [92, 34] : c == "\\" ? [92, 92] : c == "\n" ? [92, 110] : c == "\r" ? [92, 114] : c == "\t" ? [92, 116] : [ord(c)])]);
echo(esc("a\"b\\c\nd\te☺"));
echo(chr([72, 105]), ord("☺"), [for (c = "héllo") c], len("héllo"), "héllo"[1], search("l", "hello"), search("ll", "hello"), lookup(1.5, [[1, 10], [2, 20]]), concat([1], 2, [[3]]));
