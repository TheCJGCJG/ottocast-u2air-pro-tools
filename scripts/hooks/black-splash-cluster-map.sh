#!/usr/bin/env bash
# build_patched.sh hook: black splash + cluster UI page experiment.
# usage (via build_patched.sh): hook receives the extracted customer tree.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
TREE="$1"
URL="${CLUSTER_URL:-maps:/car/instrumentcluster/map}"
python3 -I "$HERE/make_black_pngs.py" "$TREE/app/logo"
python3 -I "$HERE/patch_cluster_url.py" "$TREE/app/lylinkapp" "$URL"
