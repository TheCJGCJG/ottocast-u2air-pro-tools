#!/usr/bin/env bash
# build_patched.sh hook: black splash + second alt-display request (experimental).
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
TREE="$1"
python3 -I "$HERE/make_black_pngs.py" "$TREE/app/logo"
python3 -I "$HERE/patch_second_display.py" "$TREE/app/lylinkapp" ${DISPLAY2_URL:+"$DISPLAY2_URL"}
