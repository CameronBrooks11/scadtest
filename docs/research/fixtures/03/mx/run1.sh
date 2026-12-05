#!/bin/bash
w=$(mktemp -d -p <fixtures>/03/mx w.XXXX)
cp <fixtures>/03/mx/t.scad <fixtures>/03/mx/run.sh $w/
sed -i 's#\.\./mesh\.py#<fixtures>/03/mesh.py#' $w/run.sh
$w/run.sh "$@"
