#!/usr/bin/env bash
# build_patched.sh hook for the image you would actually leave in the car: the fixes, none of the debug tooling.
# Compare capture.sh, which also logs to the adapter's flash and serves those logs over Wi-Fi.
#
# Flags (environment variables):
#   PATCH_ALT_FPS=1            report the cluster display to the phone as 60 fps
#   PATCH_SHOWUI_URL=1         pass the car's cluster page URL (showETA=yes etc.) through to the phone
#   TEST_PLIST_SRC=<file>      your car's captured lyHidDes.bin, used for the head-unit info override
#   PATCH_CLUSTER_PROPERTIES=1 declare the cluster display as an instrument cluster (needs TEST_PLIST_SRC)
#   PATCH_HEVC=1               HEVC video switch in the web UI. Experimental; see docs/hevc.md
# The splash screens are always blanked to black.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
TREE="$1"
python3 -I "$HERE/make_black_pngs.py" "$TREE/app/logo"

[ -z "${PATCH_ALT_FPS:-}" ] || python3 -I "$HERE/patch_alt_fps.py" "$TREE/app/lylinkapp"
[ -z "${PATCH_SHOWUI_URL:-}" ] || python3 -I "$HERE/patch_showui_passthrough.py" "$TREE/app/lylinkapp"

if [ -n "${PATCH_CLUSTER_PROPERTIES:-}" ] && [ -z "${TEST_PLIST_SRC:-}" ]; then
	echo "PATCH_CLUSTER_PROPERTIES needs TEST_PLIST_SRC=<your captured lyHidDes.bin>" >&2; exit 1
fi
if [ -n "${TEST_PLIST_SRC:-}" ]; then
	# shellcheck disable=SC2086
	python3 -I "$HERE/make_test_plist.py" "$TEST_PLIST_SRC" "$TREE/app/test.plist" ${PATCH_CLUSTER_PROPERTIES:+--cluster-properties}
	install -m 755 "$HERE/payload/lyplist.sh" "$TREE/app/lyplist.sh"
fi

if [ -n "${PATCH_HEVC:-}" ]; then
	python3 -I "$HERE/patch_hevc_feature.py" "$TREE/app/libwcarplay_new.so"
	python3 -I "$HERE/patch_webui_hevc.py" "$TREE/ota/www/index.html"
	mkdir -p "$TREE/ota/www/cgi-bin"
	install -m 755 "$HERE/payload/hevc.cgi" "$TREE/ota/www/cgi-bin/hevc.cgi"
	install -m 755 "$HERE/payload/lyhevc.sh" "$TREE/app/lyhevc.sh"
	install -m 755 "$HERE/payload/lyrcpatch.sh" "$TREE/app/lyrcpatch.sh"
fi

# lyLink.sh: run our boot helpers at the right moments
python3 -I - "$TREE/app/lyLink.sh" <<'PY'
import os, sys
p = sys.argv[1]
s = open(p).read()
chmod = "chmod 755 /tmp/app/rcpservice\n"
launch = "nice -n -15 $WORKDIR/lylinkapp &\n"
assert s.count(chmod) == 1 and s.count(launch) == 1, "lyLink.sh does not look as expected"
before = ""
if os.environ.get("PATCH_HEVC"):
    s = s.replace(chmod, chmod + "$WORKDIR/lyrcpatch.sh\n")      # after `lypack d`, before rcpservice starts
    before += "$WORKDIR/lyhevc.sh\n"
if os.environ.get("TEST_PLIST_SRC"):
    before += "$WORKDIR/lyplist.sh\n"
open(p, "w").write(s.replace(launch, before + launch))
print("lyLink.sh: boot helpers added" if before else "lyLink.sh: unchanged")
PY
