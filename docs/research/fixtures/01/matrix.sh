#!/usr/bin/env bash
# Exit-code / stream matrix. Usage: matrix.sh <outdir>
set -u
D=<fixtures>/01
F3=$D/fx
F2=$D/fx2d
OUT=$1
mkdir -p "$OUT/runs" "$OUT/files"
mkdir -p "$F2"
for f in "$F3"/*.scad; do
  sed -e 's/cube(2, center=true)/square(2, center=true)/' -e 's/cube(1)/square(1)/g' "$f" > "$F2/$(basename "$f")"
done

# name|args (OUTF is replaced by output path)|dim
SPECS=(
  "echo|-o OUTF.echo|0"
  "echo-stdout|--export-format echo -o -|0"
  "csg|-o OUTF.csg|0"
  "ast|-o OUTF.ast|0"
  "term|-o OUTF.term|0"
  "stl|-o OUTF.stl|3"
  "asciistl-fmt|--export-format asciistl -o OUTF.bin|3"
  "binstl-fmt|--export-format binstl -o OUTF.bin|3"
  "off|-o OUTF.off|3"
  "3mf|-o OUTF.3mf|3"
  "png|-o OUTF.png|3"
  "svg|-o OUTF.svg|2"
  "dxf|-o OUTF.dxf|2"
)

printf 'bin\tfixture\tformat\thw\trc\tstdout_bytes\tstderr_bytes\toutfile_bytes\n' > "$OUT/matrix.tsv"
for bin in openscad-stable openscad; do
  for spec in "${SPECS[@]}"; do
    IFS='|' read -r name args dim <<< "$spec"
    if [ "$dim" = 2 ]; then FX=$F2; else FX=$F3; fi
    for fx in "$FX"/*.scad; do
      base=$(basename "$fx" .scad)
      for hw in 0 1; do
        tag="$bin.$base.$name.hw$hw"
        outf="$OUT/files/$tag"
        a=${args//OUTF/$outf}
        hwarg=()
        [ "$hw" = 1 ] && hwarg=(--hardwarnings)
        # shellcheck disable=SC2086
        timeout 120 "$bin" "${hwarg[@]}" $a "$fx" > "$OUT/runs/$tag.stdout" 2> "$OUT/runs/$tag.stderr"
        rc=$?
        ob=$(cat "$outf".* 2>/dev/null | wc -c)
        printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$bin" "$base" "$name" "$hw" "$rc" \
          "$(wc -c < "$OUT/runs/$tag.stdout")" "$(wc -c < "$OUT/runs/$tag.stderr")" "$ob" >> "$OUT/matrix.tsv"
      done
    done
  done
done
echo done
