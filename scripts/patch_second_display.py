#!/usr/bin/env python3
"""Make lylinkapp also show/hide a UI page on the *second* alt display (index 2).

usage: patch_second_display.py <path/to/lylinkapp> [url]
       default url: maps:/car/instrumentcluster/instructioncard

Firmware 2702 / 26102316 only; EXPERIMENTAL. Background (see docs/working-notes/findings.md):
the car-side show command (0x2027) and hide command in CCmdClient::ap_monitor
each make one call to the wrapper at 0x1e004, which calls ShowUI/StopUI for
display index 1. libwcarplay's ShowUI accepts indices 0..2, but index 2 is never
used. This patch leaves the existing index-1 calls untouched and, right after
each, runs a small code cave that makes the same call for index 2.

Layout (all inside unreferenced zero padding in the read-only+executable segment):
    0x312ea  new URL string (NUL terminated)
    0x31318  cave (A32 code, 44 bytes) + one literal word

    show:  bl getter ; ldr r2,=url ; mov r3,#1 ; add r2,pc,r2 ; b tail
    hide:  bl getter ; mov r3,#0   ; mov r2,#0
    tail:  mov r1,#2 ; bl 0x1e004  ; b 0x227a8        (back to the dispatch loop)

and two original `b 0x227a8` instructions (at 0x22a5c and 0x22d28) are redirected
to `show` and `hide`. Only r0-r3 are touched, as in the original call sequence.
Every offset and expected instruction word is checked first; on any mismatch the
script refuses to modify the file.
"""
import struct
import sys

BASE = 0x10000                      # file offset = va - BASE in the main segment
GETTER, WRAPPER, LOOP = 0x1E5F4, 0x1E004, 0x227A8
SHOW_SITE, HIDE_SITE = 0x22A5C, 0x22D28
SHOW_ORIG, HIDE_ORIG = 0xEAFFFF51, 0xEAFFFE9E     # `b 0x227a8`
URL_VA = 0x312EA                    # first padding byte after "/tmp/lylinks\0"
CAVE_VA = 0x31318                   # 4-aligned
PAD_END = 0x31348                   # first non-padding byte


def b(addr, target, link=False):
    off = (target - (addr + 8)) >> 2
    assert (target - (addr + 8)) % 4 == 0 and -(1 << 23) <= off < (1 << 23)
    return (0xEB000000 if link else 0xEA000000) | (off & 0xFFFFFF)


path = sys.argv[1]
url = (sys.argv[2] if len(sys.argv) > 2 else "maps:/car/instrumentcluster/instructioncard").encode() + b"\x00"
d = bytearray(open(path, "rb").read())
assert d[:4] == b"\x7fELF", "not an ELF file"

def rd(va): return struct.unpack("<I", d[va - BASE:va - BASE + 4])[0]
def wr(va, w): d[va - BASE:va - BASE + 4] = struct.pack("<I", w)

# --- pre-checks: the binary must be exactly the firmware this was written for
assert rd(SHOW_SITE) == SHOW_ORIG and rd(HIDE_SITE) == HIDE_ORIG, "dispatch branches are not as expected"
assert rd(0x22A58) == b(0x22A58, WRAPPER, True), "show-site call to wrapper not as expected"
assert rd(0x22D24) == b(0x22D24, WRAPPER, True), "hide-site call to wrapper not as expected"
assert rd(0x22A44) == b(0x22A44, GETTER, True), "show-site getter call not as expected"
assert rd(0x22D14) == b(0x22D14, GETTER, True), "hide-site getter call not as expected"
assert d[URL_VA - 1 - BASE:URL_VA - BASE] == b"\x00", "byte before the padding is not a string terminator"
cave_len = 0x30                     # 11 instructions + 1 literal
assert URL_VA + len(url) <= CAVE_VA, "URL overlaps cave"
assert CAVE_VA + cave_len <= PAD_END, "cave runs past the padding"
assert all(x == 0 for x in d[URL_VA - BASE:PAD_END - BASE]), "padding is not all zero"

# --- assemble the cave (A32)
SHOW, HIDE, TAIL, LIT = CAVE_VA, CAVE_VA + 0x14, CAVE_VA + 0x20, CAVE_VA + 0x2C
add_va = CAVE_VA + 0x0C
code = {
    SHOW + 0x00: b(SHOW + 0x00, GETTER, True),       # bl getter
    SHOW + 0x04: 0xE59F2000 | (LIT - (SHOW + 0x04 + 8)),  # ldr r2,[pc,#..] -> literal
    SHOW + 0x08: 0xE3A03001,                          # mov r3,#1
    SHOW + 0x0C: 0xE08F2002,                          # add r2,pc,r2
    SHOW + 0x10: b(SHOW + 0x10, TAIL),                # b tail
    HIDE + 0x00: b(HIDE + 0x00, GETTER, True),        # bl getter
    HIDE + 0x04: 0xE3A03000,                          # mov r3,#0
    HIDE + 0x08: 0xE3A02000,                          # mov r2,#0
    TAIL + 0x00: 0xE3A01002,                          # mov r1,#2
    TAIL + 0x04: b(TAIL + 0x04, WRAPPER, True),       # bl wrapper
    TAIL + 0x08: b(TAIL + 0x08, LOOP),                # b dispatch loop
    LIT: (URL_VA - (add_va + 8)) & 0xFFFFFFFF,        # PIC literal for the URL
}
assert 0 <= LIT - (SHOW + 0x04 + 8) < 4096
for va, w in code.items():
    wr(va, w)
d[URL_VA - BASE:URL_VA - BASE + len(url)] = url
wr(SHOW_SITE, b(SHOW_SITE, SHOW))
wr(HIDE_SITE, b(HIDE_SITE, HIDE))
open(path, "wb").write(d)
print(f"patched {path}: url at {URL_VA:#x}, cave at {CAVE_VA:#x}, show->{SHOW:#x} hide->{HIDE:#x}")
