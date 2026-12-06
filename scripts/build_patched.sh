#!/usr/bin/env bash
# Build a patched update image from a stock one by editing the customer squashfs.
# usage: build_patched.sh <stock update.img> <out.img> [workdir] [hook]
#   hook: optional executable run as `hook <copy-of-customer-tree>` to make edits.
#         Default hook blanks the three boot splash PNGs (make_black_pngs.py).
# Only the `customer` entry changes; kernel and sw-description are copied as-is.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
STOCK="$1"; OUT="$2"; WORK="${3:-./work}"; HOOK="${4:-}"

"$HERE/unpack.sh" "$STOCK" "$WORK"
U="$WORK/unpacked"
rm -rf "$U/patched-fs"
cp -Rp "$U/customer-fs" "$U/patched-fs"

if [[ -n "$HOOK" ]]; then
  "$HOOK" "$U/patched-fs"
else
  python3 -I "$HERE/make_black_pngs.py" "$U/patched-fs/app/logo"
fi

# Fixed timestamp (stock image build time, 2026-10-23 08:38:27 UTC) so rebuilds are
# byte-reproducible. Override with SQFS_TIME=<epoch> if you want something else.
SQFS_TIME="${SQFS_TIME:-1792744707}"

# Match the stock squashfs: xz, 256 KiB blocks, root-owned, no xattrs. The
# console node is re-added because unsquashfs could not extract it as non-root.
rm -f "$U/customer.new"
mksquashfs "$U/patched-fs" "$U/customer.new" \
  -comp xz -b 262144 -noappend -all-root -no-xattrs -quiet \
  -mkfs-time "$SQFS_TIME" -all-time "$SQFS_TIME" \
  -p "dev/console c 600 0 0 5 1"

python3 -I "$HERE/repack_swu.py" "$STOCK" "$U/customer.new" "$OUT"

echo
echo "check: only intended files should differ from the stock tree"
rm -rf "$U/verify"; unsquashfs -q -d "$U/verify" "$U/customer.new" >/dev/null 2>&1 || true
diff -rq "$U/customer-fs" "$U/verify" || true
shasum -a 256 "$OUT"
