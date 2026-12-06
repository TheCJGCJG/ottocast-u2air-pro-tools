#!/bin/sh
# Put a test head-unit info file where lylinkapp looks for its override. /data is on the
# read-only root filesystem, so mount a small RAM disk over it first. Runs (synchronously)
# before lylinkapp starts; does nothing if the image has no test.plist.
W="$(dirname "$0")"
[ -f "$W/test.plist" ] || exit 0
mount -t tmpfs -o size=64k tmpfs /data 2>/dev/null || exit 0
cp -f "$W/test.plist" /data/test.plist
