function nt(n) = n == 0 ? 0 : 1 + nt(n - 1);
echo(nt(8000));
