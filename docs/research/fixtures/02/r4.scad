function tailinf(n) = n < 0 ? 0 : tailinf(n + 1);
echo(tailinf(0));
