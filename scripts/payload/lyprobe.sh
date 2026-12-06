#!/bin/sh
# Read-only environment probe (experimental). Writes to /mnt/UDISK/btdbg:
#   probe-boot.txt  once, ~25 s after boot: tools, devices, mounts, modules
#   probe-live.txt  rewritten only when it changes: interfaces, listeners,
#                   process names (no timings), unix sockets
# Nothing here reads the vendor's sealed container or logs.
D=/mnt/UDISK/btdbg
sleep 25
{
	echo "## uname"; uname -a
	echo "## busybox applets"; busybox --list 2>/dev/null | tr '\n' ' '; echo
	echo "## wanted tools"
	for t in tcpdump tshark strace ltrace gdb gdbserver nc netcat socat ip ifconfig iw ss netstat lsof ps top dmesg logread logcat hexdump xxd od strings python python3 lua perl; do
		p="$(command -v $t 2>/dev/null)"; [ -n "$p" ] && echo "$t -> $p"
	done
	echo "## dirs"; ls /bin /sbin /usr/bin /usr/sbin /lib /usr/lib 2>/dev/null | tr '\n' ' '; echo
	echo "## /dev"; ls /dev | tr '\n' ' '; echo
	echo "## mounts"; mount
	echo "## /data writable?"; ls -ld /data 2>&1; touch /data/.w 2>&1 && echo "writable" && rm -f /data/.w
	echo "## modules"; cat /proc/modules 2>/dev/null
	echo "## cmdline"; cat /proc/cmdline
	echo "## free"; free 2>/dev/null; df 2>/dev/null
} > /tmp/.probe-boot 2>&1
cp -f /tmp/.probe-boot "$D/probe-boot.txt"; sync

while true; do
	{
		echo "## interfaces"; ifconfig 2>/dev/null || ip addr 2>/dev/null
		echo "## listeners/connections"; netstat -tunap 2>/dev/null | sed 's/ \+/ /g'
		echo "## unix sockets"; cat /proc/net/unix 2>/dev/null
		echo "## processes (names only)"; ps 2>/dev/null | awk '{ $1=""; $2=""; $3=""; $4=""; print }' | sort
	} > /tmp/.probe-live 2>&1
	cmp -s /tmp/.probe-live "$D/probe-live.txt" || { cp -f /tmp/.probe-live "$D/probe-live.txt"; sync; }
	sleep 20
done
