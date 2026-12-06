#!/usr/bin/env python3
"""Make libwcarplay_new.so always tell the phone the accessory supports `viewAreas`.

usage: patch_viewareas_feature.py <path/to/libwcarplay_new.so>

Firmware 2702 / 26102316 only; EXPERIMENTAL. When the phone asks for the accessory's
`enabledFeatures` property (kAirPlayKey_AccessoryEnabledFeatures) the library builds an
array of feature names from flag bytes in its client structure. The order is
altScreen (+0xd47), uiContext (+0xd46), enhancedSiri (+0xd44), then viewAreas, which
is appended only if all of these hold (code at 0x2358c-0x23648):

    ldrb r3,[r4,#0xd45] ; cmp r3,#0 ; beq skip              (0x23590/0x23594)
    ldr  r3,[r4+0x1000+0x3b0] ; cmp r3,#1 ; beq append      (0x2359c/0x235a4)
    append: ldr r2,[...+0x3c0] ; cmp r2,<global> ; bne skip  (0x23644/0x23648)

On the test car the adapter replied ["altScreen"] only, although the car declares a
view area for its cluster display. This patch removes the three tests so "viewAreas"
is always appended:

    0x23594  beq skip    -> nop
    0x235a4  beq append  -> b append
    0x23648  bne skip    -> nop

The first segment of the library maps at VA 0 = file offset 0. Every word is checked
first; on any mismatch nothing is written.
"""
import struct
import sys

NOP = 0xE320F000
EDITS = [  # (address, expected word, new word)
    (0x23594, 0x0A000003, NOP),
    (0x235A4, 0x0A000022, 0xEA000022),
    (0x23648, 0x1AFFFFD6, NOP),
]
path = sys.argv[1]
d = bytearray(open(path, "rb").read())
assert d[:4] == b"\x7fELF", "not an ELF file"
for a, old, new in EDITS:
    cur = struct.unpack("<I", d[a:a + 4])[0]
    assert cur == old, f"word at {a:#x} is {cur:#010x}, expected {old:#010x}: wrong firmware build?"
# the surrounding structure must also be as read: ldrb r3,[r4,#0xd45]; cmp r3,#0 / ldr r3,[r2,#0x3b0]; cmp r3,#1
for a, w in ((0x2358C, 0xE5D43D45), (0x23590, 0xE3530000), (0x2359C, 0xE59233B0), (0x235A0, 0xE3530001)):
    assert struct.unpack("<I", d[a:a + 4])[0] == w, f"context at {a:#x} differs"
for a, old, new in EDITS:
    d[a:a + 4] = struct.pack("<I", new)
open(path, "wb").write(d)
print(f"patched {path}: viewAreas always advertised ({len(EDITS)} words)")
