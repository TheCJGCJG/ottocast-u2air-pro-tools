#!/usr/bin/env bash
# Upload an update image to the adapter over its Wi-Fi AP and watch progress.
# usage: flash.sh <update.img> [adapter-ip]
#
# Prerequisite: join the adapter's Wi-Fi network first (its name looks like
# OTTO-1234; view the password in your phone's Wi-Fi settings while connected). This script
# deliberately does not join networks or store passwords.
#
# What the vendor web page does, minus the browser: POST the file as multipart
# field "file" to /cgi-bin/index.cgi?id=upload, then poll ?id=host. States:
#   update=1,2  writing        update=3  finished, power-cycle to boot it
#   update>3    failure        update=0  idle
# After update=3, unplug and replug the adapter. The Mac drops off the adapter's
# Wi-Fi during the reboot; rejoin it and read the version to confirm.
# Keep it on steady power throughout. Recovery = re-upload the stock image.
set -euo pipefail

IMG="$1"
IP="${2:-192.168.1.101}"
URL="http://$IP/cgi-bin/index.cgi"

host() {
  curl -s -m4 "$URL?id=host" | python3 -I -c \
    "import sys,json;j=json.load(sys.stdin);print(j['sys']['appver'],'update='+str(j['update']))" 2>/dev/null || true
}

echo "image:   $(shasum -a 256 "$IMG" | cut -c1-16)…"
before="$(host)"; [[ -n "$before" ]] || { echo "adapter not answering at $IP"; exit 1; }
echo "adapter: $before"
read -r -p "Upload now? [y/N] " yn; [[ "$yn" == [yY]* ]] || exit 0

curl -fsS -m180 -F "file=@$IMG;filename=blob" "$URL?id=upload"; echo

last=""
for i in $(seq 1 120); do
  out="$(host)"; out="${out:-no-response}"
  [[ "$out" != "$last" ]] && { echo "$((i*3))s: $out"; last="$out"; }
  [[ "$out" == *update=3 ]] && { echo "finished: power-cycle the adapter now"; exit 0; }
  sleep 3
done
echo "timed out waiting for update=3"; exit 1
