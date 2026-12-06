#!/usr/bin/env bash
# Unpack a stock update.img into WORK/unpacked/{swu,customer-fs}.
# usage: unpack.sh <update.img> [workdir]
# Needs: python3, bsdtar (macOS has it), unsquashfs (brew install squashfs).
#
# update.img layout: "<md5 of the rest>  update.swu\n" + an SWUpdate cpio archive
# (newc CRC variant, magic 070702) holding sw-description, kernel (Android boot
# image) and customer (xz squashfs with the app, web UI and splash images).
set -euo pipefail

IMG="$1"
WORK="${2:-./work}"
OUT="$WORK/unpacked"
rm -rf "$OUT"; mkdir -p "$OUT/swu"

python3 -I - "$IMG" "$OUT/update.cpio" <<'PY'
import hashlib, sys
d = open(sys.argv[1], "rb").read()
i = d.find(b"070702")
assert 0 < i < 128, "cpio magic not found near start"
body = d[i:]
ok = hashlib.md5(body).hexdigest().encode() == d[:32]
print("md5 header matches payload:", ok)
open(sys.argv[2], "wb").write(body)
PY

bsdtar -xf "$OUT/update.cpio" -C "$OUT/swu"
ls -l "$OUT/swu"

# unsquashfs as a normal user cannot create /dev/console (char device 5,1); the
# rebuild step re-adds it with a pseudo-file, so the warning is expected.
unsquashfs -q -d "$OUT/customer-fs" "$OUT/swu/customer" || true
echo "customer tree: $OUT/customer-fs"
