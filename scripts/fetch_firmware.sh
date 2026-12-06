#!/usr/bin/env bash
# Download the vendor's public firmware release for a model code into WORK/stock.
# usage: fetch_firmware.sh [model-code] [workdir]
#   model-code: the middle field of the adapter's appver (26042313.2702.2 -> 2702)
# The manifest and image are public (the adapter's own web page fetches the same
# URL). The "test" entries in the manifest are deliberately ignored.
set -euo pipefail

MODEL="${1:-2702}"
WORK="${2:-./work}"
# ".2" at the end of appver selects the overseas bucket; ".1" would be cpbox/oss-cn-shenzhen
BASE="https://cpbox-abroad.oss-us-west-1.aliyuncs.com/${MODEL}"

mkdir -p "$WORK/stock"
curl -fsS "$BASE/version.json" -o "$WORK/stock/version.json"
echo "manifest:"; cat "$WORK/stock/version.json"; echo

VER=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["appver"])' "$WORK/stock/version.json")
OUT="$WORK/stock/update-${VER%%.*}.img"
curl -fsS "$BASE/update.img" -o "$OUT"
shasum -a 256 "$OUT" | tee "$OUT.sha256"
echo "saved $OUT"
