#!/bin/bash
# usage: run.sh OP KIND D ROT
cd "$(dirname "$0")"
OP=$1 KIND=$2 D=$3 ROT=$4
for eng in stable nCGAL nManifold; do
  case $eng in
    stable) cmd=(openscad-stable);; nCGAL) cmd=(openscad --backend CGAL);; nManifold) cmd=(openscad --backend Manifold);;
  esac
  out=o_${eng}_${OP}_${KIND}_${D}_${ROT}.stl
  rm -f $out
  "${cmd[@]}" --export-format asciistl -o $out -D OP=$OP -D KIND=$KIND -D D=$D -D ROT=$ROT t.scad > log.txt 2>&1
  ec=$?
  msg=$(grep -o -e 'top level object is empty' -e 'may not be a valid 2-manifold' log.txt | sort -u | tr '\n' ';')
  if [ -s $out ]; then m=$(python3 ../mesh.py $out | python3 -c 'import json,sys;r=json.load(sys.stdin);print("tris=%d vol=%.3g evol=%.3g vcomp=%d ecomp=%d bad=%d"%(r["tris"],r["volume"],r["volume_exact"],r["vcomp"],r["ecomp"],r["bad_edges"]))'); else m="nofile"; fi
  echo "$OP $KIND $D $ROT $eng exit=$ec $msg $m"
done
