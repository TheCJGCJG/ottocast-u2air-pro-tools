#!/usr/bin/env bash
# Build the image that gives a CarPlay instrument cluster its own map and ETA cards
# (Polestar 2 tested; firmware 26102316.2702.2 only).
# usage: build_dual_display.sh <stock update.img> <out.img> <your lyHidDes.bin> [workdir]
#
# <your lyHidDes.bin> is your car's CarPlay display description. It is car-specific and not
# in this repo: capture it once from your own adapter (see docs/dual-display.md).
# The image contains: the car's showUI URL passed through to the phone (ETA cards), the
# cluster declared as an instrument cluster (independent map), and 60 fps on the cluster.
# Also blanks the boot splash. No logging, capture or debug tooling is included (hooks/release.sh).
# Set PATCH_HEVC=1 for the experimental HEVC switch (docs/hevc.md).
# Needs python3 and the tools build_patched.sh needs (bsdtar, unsquashfs).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
STOCK="$1"; OUT="$2"; SRC="$3"; WORK="${4:-./work/dual}"
[[ -f "$SRC" ]] || { echo "no such file: $SRC" >&2; exit 1; }
PATCH_ALT_FPS=1 PATCH_SHOWUI_URL=1 PATCH_CLUSTER_PROPERTIES=1 TEST_PLIST_SRC="$SRC" \
  "$HERE/build_patched.sh" "$STOCK" "$OUT" "$WORK" "$HERE/hooks/release.sh"
echo "built $OUT"
shasum -a 256 "$OUT"
