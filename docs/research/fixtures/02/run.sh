#!/bin/bash
# usage: run.sh file.scad [extra args]  -> prints for both binaries: echo output, stderr, exit
f=$1; shift
for b in openscad-stable openscad; do
  echo "=== $b"
  $b -o "${f%.scad}.$b.echo" "$@" "$f" 2> "${f%.scad}.$b.err"; rc=$?
  echo "--- echo"; cat "${f%.scad}.$b.echo" 2>/dev/null
  echo "--- stderr"; cat "${f%.scad}.$b.err"
  echo "--- exit $rc"
done
