#!/bin/sh
# HEVC switch for the adapter's web UI (see docs/hevc.md).
#   GET /cgi-bin/hevc.cgi          -> {"hevc":0|1,"saved":0|1}
#   GET /cgi-bin/hevc.cgi?set=1    switch on  (the car-side part takes effect after a power cycle)
#   GET /cgi-bin/hevc.cgi?set=0    switch off
# The saved copy lives in /mnt/UDISK under a name the updater's cleanup keeps (ly_wifi_list*).
echo "Content-Type: application/json"
echo
case "$QUERY_STRING" in
set=1) : > /mnt/UDISK/ly_wifi_list_hevc; : > /tmp/ly_hevc; sync ;;
set=0) rm -f /mnt/UDISK/ly_wifi_list_hevc /tmp/ly_hevc; sync ;;
esac
saved=0; [ -f /mnt/UDISK/ly_wifi_list_hevc ] && saved=1
if [ -f /tmp/ly_hevc ]; then echo "{\"hevc\":1,\"saved\":$saved}"; else echo "{\"hevc\":0,\"saved\":$saved}"; fi
