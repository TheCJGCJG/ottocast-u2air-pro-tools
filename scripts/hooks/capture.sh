#!/usr/bin/env bash
# build_patched.sh hook: black splash + debug capture of head-unit data files (experimental).
# lylinkapp's log lines are redirected to stderr by patch_log_to_stderr.py. After a car session read
# http://<adapter>/dbg/{lyHidDes.bin,ly_alt_screen,iapinfo.bin,tmp-names.txt,
# lylinkapp.head.log,lylinkapp.tail.log,dmesg.txt} from the adapter's Wi-Fi.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
TREE="$1"
python3 -I "$HERE/make_black_pngs.py" "$TREE/app/logo"
# make lylinkapp's own log lines go to stderr (-> /tmp/lylinkapp.log, see below)
python3 -I "$HERE/patch_log_to_stderr.py" "$TREE/app/lylinkapp"
# CAPTURE_VIDEO=1 (needs clang with the ARM target): also record the cluster display's video
# key frames, and launch lylinkapp through lylaunch.sh, which falls back to the stock copy
# (lylinkapp.stock) if the patched one is not running 10 s after start.
if [ -n "${CAPTURE_VIDEO:-}" ]; then
	cp -p "$TREE/app/lylinkapp" "$TREE/app/lylinkapp.stock"
	install -m 755 "$HERE/payload/lylaunch.sh" "$TREE/app/lylaunch.sh"
	python3 -I "$HERE/patch_capture_alt1.py" "$TREE/app/lylinkapp"
fi
# PATCH_VIEWAREAS=1: make libwcarplay always advertise the viewAreas feature to the phone.
if [ -n "${PATCH_VIEWAREAS:-}" ]; then
	python3 -I "$HERE/patch_viewareas_feature.py" "$TREE/app/libwcarplay_new.so"
fi
# PATCH_ALT_URLS=1: advertise only maps:/car/instrumentcluster (what the car declares), not also /map
# and /instructioncard.
if [ -n "${PATCH_ALT_URLS:-}" ]; then
	python3 -I "$HERE/patch_alt_urls.py" "$TREE/app/libwcarplay_new.so"
fi
# PATCH_ALT_FPS=1: tell the phone the cluster display is 60 fps (the car declares 60; stock says 30).
if [ -n "${PATCH_ALT_FPS:-}" ]; then
	python3 -I "$HERE/patch_alt_fps.py" "$TREE/app/lylinkapp"
fi
# PATCH_DUAL_CLUSTER=1: declare a two-stream cluster (map on display 1, instruction card on display 2).
if [ -n "${PATCH_DUAL_CLUSTER:-}" ]; then
	python3 -I "$HERE/patch_dual_cluster.py" "$TREE/app/lylinkapp"
fi
# PATCH_SHOWUI_URL=1: show the cluster page URL the car asked for (with its showETA/showCompass flags)
# instead of the fixed "maps:/car/instrumentcluster". Not combinable with the other URL/second-display patches.
if [ -n "${PATCH_SHOWUI_URL:-}" ]; then
	python3 -I "$HERE/patch_showui_passthrough.py" "$TREE/app/lylinkapp"
fi
# PATCH_HEVC=1: offer HEVC (H.265) video to the phone when the switch is on, and add the switch to the web UI
# (an "HEVC video" row under GPS; default off; a re-flash resets it to off). See docs/hevc.md.
if [ -n "${PATCH_HEVC:-}" ]; then
	python3 -I "$HERE/patch_hevc_feature.py" "$TREE/app/libwcarplay_new.so"
	python3 -I "$HERE/patch_webui_hevc.py" "$TREE/ota/www/index.html"
	mkdir -p "$TREE/ota/www/cgi-bin"
	install -m 755 "$HERE/payload/hevc.cgi" "$TREE/ota/www/cgi-bin/hevc.cgi"
	install -m 755 "$HERE/payload/lyhevc.sh" "$TREE/app/lyhevc.sh"
	install -m 755 "$HERE/payload/lyrcpatch.sh" "$TREE/app/lyrcpatch.sh"
fi
# TEST_PLIST_SRC=<captured lyHidDes.bin> [TEST_PLIST_SET="k.v=x k2=y"]: ship a modified head-unit
# info file, put in place at boot as /data/test.plist (see payload/lyplist.sh).
# PATCH_CLUSTER_PROPERTIES=1 (needs TEST_PLIST_SRC): also declare the cluster display as an instrument
# cluster (see make_test_plist.py --cluster-properties). With PATCH_SHOWUI_URL this gives the cluster its own
# map and ETA cards.
if [ -n "${PATCH_CLUSTER_PROPERTIES:-}" ] && [ -z "${TEST_PLIST_SRC:-}" ]; then
	echo "PATCH_CLUSTER_PROPERTIES needs TEST_PLIST_SRC=<your captured lyHidDes.bin>" >&2; exit 1
fi
if [ -n "${TEST_PLIST_SRC:-}" ]; then
	# shellcheck disable=SC2086
	python3 -I "$HERE/make_test_plist.py" "$TEST_PLIST_SRC" "$TREE/app/test.plist" ${PATCH_CLUSTER_PROPERTIES:+--cluster-properties} ${TEST_PLIST_SET:-}
	install -m 755 "$HERE/payload/lyplist.sh" "$TREE/app/lyplist.sh"
fi
# EXPOSE_RCP=1: serve the RAM-unpacked car-facing binary at /rcp/ (read-only, for analysis).
if [ -n "${EXPOSE_RCP:-}" ]; then
	: > "$TREE/app/rcp_expose"
fi
install -m 755 "$HERE/payload/lycapture.sh" "$TREE/app/lycapture.sh"
install -m 755 "$HERE/payload/lyprobe.sh" "$TREE/app/lyprobe.sh"
python3 -I - "$TREE/app/lyLink.sh" <<'PY'
import sys
p = sys.argv[1]
s = open(p).read()
anchor = "$WORKDIR/lyUpdate.sh $WORKDIR &\n"
assert s.count(anchor) == 1, "lyLink.sh does not look as expected"
open(p, "w").write(s.replace(anchor, anchor + "$WORKDIR/lycapture.sh &\n"))
print("lyLink.sh: added one line launching lycapture.sh")
PY
python3 -I - "$TREE/app/lyLink.sh" <<'PY'
import sys
p = sys.argv[1]
s = open(p).read()
old = "nice -n -15 $WORKDIR/lylinkapp &\n"
assert s.count(old) == 1, "lylinkapp launch line not as expected"
import os
if os.environ.get("CAPTURE_VIDEO"):
    new, msg = "$WORKDIR/lylaunch.sh &\n", "launched via lylaunch.sh (stock fallback)"
else:
    new, msg = "nice -n -15 $WORKDIR/lylinkapp > /tmp/lylinkapp.log 2>&1 &\n", "output redirected to /tmp/lylinkapp.log"
if os.environ.get("TEST_PLIST_SRC"):
    new = "$WORKDIR/lyplist.sh\n" + new
    msg += " (lyplist.sh runs first)"
if os.environ.get("PATCH_HEVC"):
    new = "$WORKDIR/lyhevc.sh\n" + new
    msg += " (lyhevc.sh runs first)"
open(p, "w").write(s.replace(old, new))
print("lyLink.sh: lylinkapp " + msg)
if os.environ.get("PATCH_HEVC"):
    s = open(p).read()
    a = "chmod 755 /tmp/app/rcpservice\n"
    assert s.count(a) == 1, "rcpservice chmod line not as expected"
    open(p, "w").write(s.replace(a, a + "$WORKDIR/lyrcpatch.sh\n"))
    print("lyLink.sh: lyrcpatch.sh runs between lypack d and rcpservice")
PY
