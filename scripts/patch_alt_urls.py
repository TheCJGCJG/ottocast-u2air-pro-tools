#!/usr/bin/env python3
"""Make libwcarplay_new.so advertise only the base cluster page, like the car does.

usage: patch_alt_urls.py <path/to/libwcarplay_new.so>

Firmware 2702 / 26102316 only; EXPERIMENTAL. The test car's head-unit info lists a single
cluster UI page: altScreenSuggestUIURLs = ["maps:/car/instrumentcluster"]. The library
ignores that and, when it creates its default configuration table (inside the function
containing 0x2c420-0x2c4f8), sets all three page flags to true, so the phone is told
"Supported Alt Screen URLs": instrumentcluster/map, instrumentcluster/instructioncard
and instrumentcluster.

    0x2c470  mov r2,#1 ; strb r2,[r0]   (altScreenSuggestUIURLs.instructionCard)
    0x2c4b0  mov r2,#1 ; strb r2,[r0]   (altScreenSuggestUIURLs.map)
    0x2c4f0  mov r2,#1 ; strb r2,[r0]   (altScreenSuggestUIURLs.instrumentCluster)  <- left as is

This patch changes the first two to `mov r2,#0`. VA = file offset in this segment. Every word
and its context is checked first.
"""
import struct
import sys

MOV1, MOV0 = 0xE3A02001, 0xE3A02000
STRB = 0xE5C02000
SITES = (0x2C470, 0x2C4B0)
path = sys.argv[1]
d = bytearray(open(path, "rb").read())
assert d[:4] == b"\x7fELF", "not an ELF file"
rd = lambda a: struct.unpack("<I", d[a:a + 4])[0]
for a in SITES + (0x2C4F0,):
    assert rd(a) == MOV1 and rd(a + 4) == STRB, f"code at {a:#x} is not `mov r2,#1; strb r2,[r0]`"
for a in SITES:
    d[a:a + 4] = struct.pack("<I", MOV0)
open(path, "wb").write(d)
print(f"patched {path}: instructionCard and map page flags default to false (instrumentCluster stays true)")
