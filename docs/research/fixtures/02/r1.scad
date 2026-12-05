function nontail(n) = n == 0 ? 0 : 1 + nontail(n - 1);
function tail(n, acc=0) = n == 0 ? acc : tail(n - 1, acc + 1);
echo(tail1e6 = tail(1000000));
echo(nt1e3 = nontail(1000));
echo(nt1e4 = nontail(10000));
echo(nt1e5 = nontail(100000));
echo("after");
