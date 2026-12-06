#!/bin/sh
# Restore the HEVC switch at boot. The web UI toggle (hevc.cgi) keeps it as /mnt/UDISK/ly_wifi_list_hevc;
# the patched libwcarplay looks for /tmp/ly_hevc whenever a CarPlay session starts. The updater's
# format_udisk.sh deletes every /mnt/UDISK entry except a few names, so the file is named to match its
# ly_wifi_list* exception (a plain ly_hevc was wiped, and the switch read Off after every power cycle).
L=/tmp/hevc_boot.log
echo "lyhevc.sh ran $(date) flag=$([ -f /mnt/UDISK/ly_wifi_list_hevc ] && echo yes || echo no)" >> $L
[ -f /mnt/UDISK/ly_wifi_list_hevc ] && : > /tmp/ly_hevc
ls -l /tmp/ly_hevc >> $L 2>&1
exit 0
