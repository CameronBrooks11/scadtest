o = object(a=1, b="x\ny", c=[1,2], d=undef);
echo(o);
echo(str(o));
echo(o.a, o["b"], has_key(o, "c"), is_object(o), o == object(a=1, b="x\ny", c=[1,2], d=undef), o.zz);
echo([for (k = o) k]);
