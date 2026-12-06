#!/usr/bin/env bash
# Rebuild every documented variant from the stock image and print their hashes.
# usage: build_variants.sh <stock update.img> [outdir] [workdir]
#
# Builds are byte-reproducible, so the hashes should match across machines for
# the same stock image (checked against SHA256SUMS in the firmware folder).
#   black-splash.img      three boot splash PNGs replaced with black
#   cluster-map.img       black splash + cluster page changed to .../map  (negative result)
#   second-display.img    black splash + extra request for alt display 2  (experimental)
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
STOCK="$1"; OUT="${2:-./out}"; WORK="${3:-./work}"
mkdir -p "$OUT"

"$HERE/build_patched.sh" "$STOCK" "$OUT/black-splash.img"       "$WORK/a"
"$HERE/build_patched.sh" "$STOCK" "$OUT/cluster-map.img"        "$WORK/b" "$HERE/hooks/black-splash-cluster-map.sh"
"$HERE/build_patched.sh" "$STOCK" "$OUT/second-display.img"     "$WORK/c" "$HERE/hooks/black-splash-second-display.sh"

echo; echo "== variants"; (cd "$OUT" && shasum -a 256 black-splash.img cluster-map.img second-display.img)
