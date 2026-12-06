#!/usr/bin/env python3
"""Tell the phone the cluster display runs at 60 fps instead of 30.

usage: patch_alt_fps.py <path/to/lylinkapp>

Firmware 2702 / 26102316 only; EXPERIMENTAL. lylinkapp builds its cluster-display
configuration in one function: `mov r9,#30` at 0x1d678 is the frame rate, stored at
sp+0x23c (0x1d7a4) and sp+0x258 (0x1d848; becomes supports.enabledFeatures.altScreen.stream1.maxFPS
in libwcarplay's config). The car itself declares maxFPS 60 for the cluster display and the
car-side service already runs the cluster stream at 60, so only the phone-facing value is low.

The patch changes that one instruction to `mov r9,#60`. VA = file offset + 0x10000.
Both uses of r9 are checked first, and so is the absence of any other r9 write in between.
"""
import struct
import sys

BASE = 0x10000
SITE, MOV30, MOV60 = 0x1D678, 0xE3A0901E, 0xE3A0903C
USES = {0x1D7A4: 0xE58D923C, 0x1D848: 0xE58D9258}      # str r9,[sp,#0x23c] / [sp,#0x258]
END = 0x1D850

d = bytearray(open(sys.argv[1], "rb").read())
assert d[:4] == b"\x7fELF", "not an ELF file"
rd = lambda va: struct.unpack("<I", d[va - BASE:va - BASE + 4])[0]
assert rd(SITE) == MOV30, "fps constant is not as expected (already patched, or another build)"
for va, w in USES.items():
    assert rd(va) == w, f"use of r9 at {va:#x} is not as expected"
for va in range(SITE + 4, END, 4):
    w = rd(va)
    if va in USES:
        continue
    # reject any data-processing / load instruction (condition AL) whose destination is r9
    cls = (w >> 26) & 3
    is_load = cls == 1 and (w >> 20) & 1
    is_dp = cls == 0 and (w >> 25) & 1 or (cls == 0 and not (w >> 4) & 1)
    if (w >> 28) == 0xE and ((w >> 12) & 0xF) == 9 and (is_load or (cls == 0 and not (w & 0x0FC000F0 == 0x90))):
        if not (cls == 1 and not (w >> 20) & 1):          # a store has r9 as source, not destination
            raise AssertionError(f"another instruction writes r9 at {va:#x}: {w:#010x}")
d[SITE - BASE:SITE - BASE + 4] = struct.pack("<I", MOV60)
open(sys.argv[1], "wb").write(d)
print(f"patched {sys.argv[1]}: cluster fps 30 -> 60 (word at {SITE:#x})")
