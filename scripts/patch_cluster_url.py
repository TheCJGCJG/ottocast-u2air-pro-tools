#!/usr/bin/env python3
"""Change the instrument-cluster UI page that lylinkapp asks the phone to show.

usage: patch_cluster_url.py <path/to/lylinkapp> [url]
       default url: maps:/car/instrumentcluster/map

Firmware 2702 / 26102316 only. lylinkapp handles the car-side command 0x2027 by
calling ShowUI(display 1, "maps:/car/instrumentcluster"). That string has no
room to grow, so this script:
  1. writes the new string into a run of unreferenced zero padding in .rodata
     (file offset 0x212f0), and
  2. rewrites the one PC-relative literal that points at the old string
     (file offset 0x12e94) so it points at the new one.
Nothing else in the binary changes (new string bytes + one 32-bit word).

Every offset is checked against what was seen when this was written, and the
script refuses to run on a binary that does not match, so a different firmware
build fails loudly instead of being corrupted.
"""
import struct
import sys

OLD_STR_OFF = 0x1F97C            # file offset of the original string
OLD_STR = b"maps:/car/instrumentcluster\x00"
LIT_OFF = 0x12E94                # PIC literal pool word loaded at 0x22a48
LIT_ORIG = 0xCF20                # = 0x2f97c - (0x22a54 + 8)
ADD_VA = 0x22A54                 # address of the `add r2, pc, r2`
NEW_STR_OFF = 0x212F0            # padding, va = off + 0x10000
BASE_VA = 0x10000
PAD_MAX = 0x31348 - 0x312F0      # bytes of zero padding available from NEW_STR_OFF

path = sys.argv[1]
url = (sys.argv[2] if len(sys.argv) > 2 else "maps:/car/instrumentcluster/map").encode() + b"\x00"

d = bytearray(open(path, "rb").read())
assert d[:4] == b"\x7fELF", "not an ELF file"
assert bytes(d[OLD_STR_OFF:OLD_STR_OFF + len(OLD_STR)]) == OLD_STR, "original string not where expected"
assert struct.unpack("<I", d[LIT_OFF:LIT_OFF + 4])[0] == LIT_ORIG, "literal pool word is not the expected value"
assert len(url) <= PAD_MAX, "new string too long for the padding"
assert all(b == 0 for b in d[NEW_STR_OFF:NEW_STR_OFF + len(url)]), "padding is not all zero"

new_va = NEW_STR_OFF + BASE_VA
new_lit = (new_va - (ADD_VA + 8)) & 0xFFFFFFFF
d[NEW_STR_OFF:NEW_STR_OFF + len(url)] = url
d[LIT_OFF:LIT_OFF + 4] = struct.pack("<I", new_lit)
open(path, "wb").write(d)
print(f"patched {path}: string at va {new_va:#x}, literal {LIT_ORIG:#x} -> {new_lit:#x}, url {url[:-1].decode()}")
