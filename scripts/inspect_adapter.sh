#!/usr/bin/env bash
# Read-only look at a running adapter: status JSON (serial/MACs redacted) and the
# web UI files. Changes nothing on the device.
# usage: inspect_adapter.sh [adapter-ip] [outdir]
set -euo pipefail
IP="${1:-192.168.1.101}"; OUT="${2:-./work/adapter}"
mkdir -p "$OUT"
curl -fsS -m8 "http://$IP/cgi-bin/index.cgi?id=host" | python3 -I -c '
import sys, json
j = json.load(sys.stdin); j.pop("res", None)
for k in ("sn", "wifi", "bt"):
    if k in j: j[k] = "<redacted>"
print(json.dumps(j, indent=1, ensure_ascii=False))'
for f in index.html js/cpbox.js; do
  mkdir -p "$OUT/$(dirname "$f")"; curl -fsS -m8 "http://$IP/$f" -o "$OUT/$f"
done
echo "saved web UI to $OUT"
