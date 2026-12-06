#!/bin/sh
# Boot step (runs after `lypack d` and before rcpservice starts): when the HEVC switch is on, add "hevc" to the feature
# list rcpservice sends the car (see scripts/patch_rcp_hevc.py). Patches only the RAM copy, and only if the bytes are
# exactly the stock ones. usage: lyrcpatch.sh [librcarplay.so]   (env LY_HEVC_FLAG overrides the switch file, for tests)
LIB=${1:-/tmp/app/librcarplay.so}
FLAG=${LY_HEVC_FLAG:-/mnt/UDISK/ly_wifi_list_hevc}
exec >> /tmp/hevc_boot.log 2>&1
echo "lyrcpatch.sh ran flag=$([ -f "$FLAG" ] && echo yes || echo no) lib=$([ -f "$LIB" ] && echo yes || echo no)"
[ -f "$FLAG" ] || exit 0
[ -f "$LIB" ] || { echo "lyrcpatch: $LIB missing"; exit 0; }
# the adapter has no od/xxd, so compare with cmp against small reference files
T=/tmp/lyrcpatch.t
SITE=329228 CAVE=447460
same() { # same <offset> <count> <reference file>
	dd if="$LIB" bs=1 skip="$1" count="$2" of="$T.cur" 2>/dev/null && cmp -s "$T.cur" "$3"
}
printf '\355\342\376\353' > "$T.site"
dd if=/dev/zero bs=1 count=28 of="$T.zero" 2>/dev/null
same $SITE 4 "$T.site" || { echo "lyrcpatch: site differs, not patching"; rm -f "$T".*; exit 0; }
same $CAVE 28 "$T.zero" || { echo "lyrcpatch: cave not empty, not patching"; rm -f "$T".*; exit 0; }
rm -f "$T".*
printf '\004\340\055\345\166\157\376\353\007\000\240\341\056\036\206\342\006\020\201\342\162\157\376\353\004\360\235\344' | dd of="$LIB" bs=1 seek=$CAVE conv=notrunc 2>/dev/null
printf '\164\163\000\353' | dd of="$LIB" bs=1 seek=$SITE conv=notrunc 2>/dev/null
echo "lyrcpatch: hevc added to the car feature list"
