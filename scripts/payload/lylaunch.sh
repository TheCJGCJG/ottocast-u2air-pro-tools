#!/bin/sh
# Start the patched lylinkapp. lylinkapp also brings up the Wi-Fi access point, so a
# patched binary that fails to load would leave the adapter unreachable. If it is not
# still running 10 s after launch, start the stock copy instead (kept as lylinkapp.stock).
W="$(dirname "$0")"
nice -n -15 "$W/lylinkapp" > /tmp/lylinkapp.log 2>&1 &
pid=$!
sleep 10
if ! kill -0 "$pid" 2>/dev/null; then
	echo "patched lylinkapp was not running after 10 s; started the stock copy" > /tmp/lylaunch.fallback
	nice -n -15 "$W/lylinkapp.stock" > /tmp/lylinkapp.log 2>&1 &
fi
