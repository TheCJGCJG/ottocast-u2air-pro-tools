#!/bin/sh
# Debug capture (experimental): copy the head-unit data files the CarPlay stack reads
# to persistent storage when they change, and serve them from the adapter's web
# server at http://<adapter>/dbg/<name> so they can be read after a car session.
#
# Deliberately limited to the head-unit data files below. It does NOT touch /tmp/app
# (the unpacked vendor container) unless the build ships the rcp_expose marker.
# "bt*" survives the updater's format_udisk.sh whitelist, so captures outlive a re-flash
D=/mnt/UDISK/btdbg
NOISE="^[A-Z]/(btapp|lymw|mw_ff|otto_goc|mdnsd|ly_testcp)"
(logcat >> /tmp/logcat.log 2>&1 &)
mkdir -p "$D" 2>/dev/null || exit 0

# expose over httpd once lyUpdate.sh has built /tmp/ota/www
( while [ ! -d /tmp/ota/www ]; do sleep 1; done; ln -sfn "$D" /tmp/ota/www/dbg ) &

# EXPOSE_RCP builds ship a marker next to this script. Then serve the container that
# lyLink.sh unpacked into RAM (/tmp/app, read-only) at http://<adapter>/rcp/ so the
# car-facing binary can be read. Nothing is copied to flash.
if [ -f "$(dirname "$0")/rcp_expose" ]; then
	( while [ ! -d /tmp/ota/www ]; do sleep 1; done; ln -sfn /tmp/app /tmp/ota/www/rcp ) &
fi

sync1() {
	f="/tmp/$1"
	[ -f "$f" ] || return
	sig="$(ls -l "$f")"
	[ "$sig" = "$(cat "/tmp/.cap_$1" 2>/dev/null)" ] && return
	cp -f "$f" "$D/$1" && echo "$sig" > "/tmp/.cap_$1"
	sync   # flush to flash now: the car may cut power at any moment
}

# lylinkapp's own stdout/stderr (redirected by lyLink.sh when the capture hook is used).
# Flash-friendly: keep the first 200 KB (session set-up) until it is full, then only
# rewrite the last 120 KB, at most every 30 s and only when the log has grown.
L=/tmp/lylinkapp.log
tick=0
# The raw log is dominated by per-video-frame lines (altPlayer1Process*) and blank lines. Save a
# filtered copy so the small flash holds a whole car session: the first 220 KB (set-up and the
# phone/accessory capability exchange) and the last 200 KB. Written when activity has paused for
# ~10 s, or at most about once a minute while it continues, to limit flash wear.
# Per-boot log files, so a later boot (e.g. replugged at the desk) can never overwrite the log of a
# car session: b<N>.ly.log (lylinkapp, filtered), b<N>.logcat.txt (everything except Bluetooth
# noise, which includes the car-side service's [rcpp] lines) and b<N>.info. Only the three most
# recent boots are kept (the flash is ~1.4 MB). Old-style files from earlier builds are removed.
rm -f "$D"/lylinkapp.head.log "$D"/lylinkapp.tail.log "$D"/small.log "$D"/prev.* "$D"/logcat.tail.txt \
	"$D"/session-info.txt "$D"/log-info.txt 2>/dev/null
bn="$(cat "$D/bootn" 2>/dev/null)"; bn=$((${bn:-0} + 1)); echo "$bn" > "$D/bootn"
for f in "$D"/b[0-9]*; do
	[ -e "$f" ] || continue
	k="${f##*/b}"; k="${k%%.*}"
	[ "$k" -le $((bn - 3)) ] 2>/dev/null && rm -f "$f"
done
P="$D/b$bn"
lastsz=0; idle=0; dirty=0; since=0
logsync() {
	[ -f "$L" ] || return
	sz="$(( $(wc -c < "$L") + $(wc -c < /tmp/logcat.log 2>/dev/null || echo 0) ))"
	if [ "$sz" != "$lastsz" ]; then lastsz="$sz"; dirty=1; idle=0; else idle=$((idle + 1)); fi
	since=$((since + 1))
	[ "$dirty" = 1 ] || return
	# save every ~10 s for the first 5 minutes of uptime (the adapter is often unplugged mid-session),
	# then every ~60 s to spare the flash
	up="$(cut -d. -f1 /proc/uptime)"; lim=30; [ "$up" -lt 300 ] && lim=5
	if [ "$idle" -ge 5 ] || [ "$since" -ge "$lim" ]; then
		sed -e '/altPlayer1Process/d' -e '/^$/d' "$L" > /tmp/.log.filt
		fsz="$(wc -c < /tmp/.log.filt)"
		if [ "$fsz" -le 160000 ]; then cp -f /tmp/.log.filt "$P.ly.log"
		else { head -c 100000 /tmp/.log.filt; echo; echo "=== [capture] middle omitted ==="; tail -c 60000 /tmp/.log.filt; } > "$P.ly.log"; fi
		if [ -f /tmp/logcat.log ]; then
			cat /tmp/logcat.keep /tmp/logcat.log 2>/dev/null | grep -a -v -E "$NOISE" > /tmp/.lc.filt
			lsz="$(wc -c < /tmp/.lc.filt)"
			if [ "$lsz" -le 120000 ]; then cp -f /tmp/.lc.filt "$P.logcat.txt"
			else { head -c 60000 /tmp/.lc.filt; echo; echo "=== [capture] middle omitted ==="; tail -c 60000 /tmp/.lc.filt; } > "$P.logcat.txt"; fi
		fi
		echo "boot=$bn raw=$(wc -c < "$L") filtered=$fsz logcat=$(wc -c < /tmp/logcat.log 2>/dev/null) uptime=$(cut -d' ' -f1 /proc/uptime)" > "$P.info"
		dmesg 2>/dev/null | tail -c 30000 > "$P.dmesg.txt"
		cat /proc/net/dev > "$D/net-dev.txt" 2>/dev/null
		sync
		dirty=0; since=0
	fi
}

# read-only environment probe (separate script, same output folder)
[ -x "$(dirname "$0")/lyprobe.sh" ] && "$(dirname "$0")/lyprobe.sh" &

# Cluster-display video (written by the patched lylinkapp, see patch_capture_alt1.py):
# /tmp/alt1.cap holds [u32 len][frame] records of large (key) frames, /tmp/alt1.codec
# the codec setup. /mnt/UDISK is only ~1.4 MB, so keep a small rotating window in RAM
# and copy just the newest window to flash when it has changed.
lastvid=0
vidsync() {
	[ -f /tmp/alt1.cap ] || return
	sz="$(wc -c < /tmp/alt1.cap)"
	[ "$sz" -gt 50000 ] || return
	[ "$sz" = "$lastvid" ] && return
	lastvid="$sz"
	cp -f /tmp/alt1.cap "$D/alt1.cap" && cp -f /tmp/alt1.codec "$D/alt1.codec" 2>/dev/null
	sync
}
vidrotate() {
	[ "$(wc -c < /tmp/alt1.cap 2>/dev/null || echo 0)" -gt 450000 ] && mv -f /tmp/alt1.cap /tmp/alt1.prev
	[ "$(wc -c < /tmp/alt1.codec 2>/dev/null || echo 0)" -gt 8192 ] && rm -f /tmp/alt1.codec
}

# lylinkapp only writes its detailed log while this flag file exists (checked per message)
: > /tmp/ly_debug

while true; do
	tick=$((tick + 1))
	# /tmp is RAM: stop verbose logging if the log gets large
	[ "$(wc -c < "$L" 2>/dev/null || echo 0)" -gt 15000000 ] && rm -f /tmp/ly_debug
	if [ "$(wc -c < /tmp/logcat.log 2>/dev/null || echo 0)" -gt 2000000 ]; then
		# /tmp is RAM: fold the log into a small non-Bluetooth "keep" file, then empty it
		grep -a -v -E "$NOISE" /tmp/logcat.log >> /tmp/logcat.keep
		[ "$(wc -c < /tmp/logcat.keep)" -gt 400000 ] && { tail -c 300000 /tmp/logcat.keep > /tmp/.keep.t; mv -f /tmp/.keep.t /tmp/logcat.keep; }
		: > /tmp/logcat.log
	fi
	logsync
	vidrotate
	[ $((tick % 15)) -eq 8 ] && vidsync
	for n in lyHidDes.bin ly_alt_screen iapinfo.bin; do
		sync1 "$n"
	done
	# names only (no contents): shows which ly_* flag files exist
	ls /tmp > /tmp/.cap_names 2>/dev/null
	[ "$(cat /tmp/.cap_names)" = "$(cat "$D/tmp-names.txt" 2>/dev/null)" ] || { cp -f /tmp/.cap_names "$D/tmp-names.txt"; sync; }
	sleep 2
done
