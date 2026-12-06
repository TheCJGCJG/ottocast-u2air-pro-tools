#!/usr/bin/env python3
"""Repack the Ottocast update.img with a replaced 'customer' image.

Reads the stock update.img, parses its cpio (newc/CRC, magic 070702),
replaces the data of the 'customer' entry with a new file (zero-padded to the
original size), recomputes that entry's size/check fields and the leading
MD5 header, and writes a new update image. All other entries are copied
byte-for-byte.
"""
import hashlib
import sys

stock, new_customer, out = sys.argv[1:4]

d = open(stock, "rb").read()
hdr_len = d.find(b"070702")
prefix = d[:hdr_len]          # b"<md5>  update.swu\n"
body = d[hdr_len:]
assert hashlib.md5(body).hexdigest().encode() == prefix[:32], "stock md5 header mismatch"


def pad4(n):
    return (4 - n % 4) % 4


entries = []
pos = 0
while True:
    h = body[pos:pos + 110]
    assert h[:6] == b"070702", "unexpected cpio magic at %d" % pos
    f = [int(h[6 + 8 * i:14 + 8 * i], 16) for i in range(13)]
    ino, mode, uid, gid, nlink, mtime, fsize, dmaj, dmin, rmaj, rmin, nsize, chk = f
    name_raw = body[pos + 110:pos + 110 + nsize]
    name = name_raw[:-1].decode()
    dstart = pos + 110 + nsize
    dstart += pad4(110 + nsize)
    data = body[dstart:dstart + fsize]
    end = dstart + fsize
    end += pad4(fsize)
    entries.append(dict(f=f, name=name, data=data, hdr=h))
    pos = end
    if name == "TRAILER!!!":
        break
trailing = body[pos:]

new = open(new_customer, "rb").read()
orig_size = next(e for e in entries if e["name"] == "customer")["f"][6]
assert len(new) <= orig_size, "new customer larger than stock"
new = new + b"\x00" * (orig_size - len(new))


def build(e, data):
    f = list(e["f"])
    f[6] = len(data)
    f[12] = sum(data) & 0xFFFFFFFF
    name_raw = e["name"].encode() + b"\x00"
    f[11] = len(name_raw)
    h = b"070702" + b"".join(b"%08X" % v for v in f)
    blob = h + name_raw + b"\x00" * pad4(110 + len(name_raw))
    blob += data + b"\x00" * pad4(len(data))
    return blob


res = b""
for e in entries:
    if e["name"] == "customer":
        res += build(e, new)
    else:
        rebuilt = build(e, e["data"])
        res += rebuilt
res += trailing

new_prefix = hashlib.md5(res).hexdigest().encode() + prefix[32:]
open(out, "wb").write(new_prefix + res)
print("wrote", out, len(new_prefix + res), "bytes; md5", new_prefix[:32].decode())
