#!/bin/bash
cd "$(dirname "$0")"
cat > t2.scad <<'EOF'
OP = 0; KIND = 0; D = 0;
off = KIND == 0 ? [10+D,0] : [10+D,10+D];
module A() square(10);
module B() translate(off) square(10);
if (OP == 0) intersection() { A(); B(); } else union() { A(); B(); }
EOF
for op in 0 1; do for k in 0 1; do for dd in 0 1e-9 -1e-9 1e-6 -1e-6 1e-5 -1e-5; do for eng in stable nightly; do
  case $eng in stable) cmd=(openscad-stable);; nightly) cmd=(openscad);; esac
  out=o_${eng}_${op}_${k}_${dd}.svg
  "${cmd[@]}" -o "$out" -D OP=$op -D KIND=$k -D D=$dd t2.scad > log.txt 2>&1; ec=$?
  msg=$(grep -o -e 'top level object is empty' log.txt | sort -u)
  extra=""
  if [ $eng = nightly ]; then
    extra=$(openscad -o x.svg --summary area -D OP=$op -D KIND=$k -D D=$dd t2.scad 2>&1 | grep -e 'Area' -e Contours | tr -s ' ' | tr '\n' ' ')
  fi
  np=""
  if [ -s "$out" ]; then np=$(grep -o 'M[^"]*' "$out" | head -2 | tr '\n' '|' | cut -c1-140); fi
  echo "op=$op kind=$k d=$dd $eng exit=$ec $msg $extra path=$np"
done; done; done; done
