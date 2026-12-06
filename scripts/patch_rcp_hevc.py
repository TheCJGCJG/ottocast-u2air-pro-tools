#!/usr/bin/env python3
"""Offer "hevc" to the car in the SETUP request (librcarplay.so from the unpacked rcpservice bundle).

usage: patch_rcp_hevc.py <librcarplay.so>        patch the file
       patch_rcp_hevc.py --shell                 print the dd/printf commands that payload/lyrcpatch.sh runs on the adapter

Firmware 2702 / 26102316 only; EXPERIMENTAL. rcpservice (car side) acts as the iPhone. Its SETUP request to the car carries a
fixed feature list: uiContext, viewAreas, cornerMasks, focusTransfer, altScreen. HEVC is never offered, so a car that
decodes HEVC only on request keeps its H.264 decoder (first two car tests: green screen, car reply lists only viewAreas
and altScreen). The builder appends each name with `bl 0x91c8` (r0 = array, r1 = name). This adds one more name, "hevc",
which already sits in the same string table (0x73fdd = r6 + 0x2e6, r6 being the table base the builder uses):

  0x5060c  bl 0x91c8 (append altScreen)  ->  bl cave
  cave:    push {lr}; bl 0x91c8; mov r0, r7; add r1, r6, #0x2e0; add r1, r1, #6; bl 0x91c8; pop {pc}

The cave is 28 bytes inside a 404-byte zero run (0x6d3e2..) of the read-only segment, which is executable. The bundle is
sealed in flash and unpacked into RAM at boot (lypack d), so the boot script patches the RAM copy before rcpservice starts.
"""
import struct
import sys

SITE, CAVE, APPEND = 0x5060C, 0x6D3E4, 0x91C8
ORIG_SITE = 0xEBFEE2ED
NW = 7


def bl(addr, target):
    d = target - (addr + 8)
    assert d % 4 == 0 and -(1 << 25) <= d < (1 << 25)
    return 0xEB000000 | ((d >> 2) & 0xFFFFFF)


def cave():
    return [
        0xE52DE004,                  # push {lr}
        bl(CAVE + 4, APPEND),        # bl 0x91c8      the original append (altScreen)
        0xE1A00007,                  # mov r0, r7
        0xE2861E2E,                  # add r1, r6, #0x2e0
        0xE2811006,                  # add r1, r1, #6   -> "hevc"
        bl(CAVE + 20, APPEND),       # bl 0x91c8
        0xE49DF004,                  # pop {pc}
    ]


def patches():
    return [(SITE, struct.pack("<I", bl(SITE, CAVE))), (CAVE, b"".join(struct.pack("<I", w) for w in cave()))]


def main(a):
    if a == "--shell":
        for off, b in patches():
            print(off, "".join("\\%03o" % x for x in b))
        return
    d = bytearray(open(a, "rb").read())
    assert d[:4] == b"\x7fELF"
    assert struct.unpack("<I", d[SITE:SITE + 4])[0] == ORIG_SITE, "site not as expected (already patched?)"
    assert d[0x91C8:0x91CC] == struct.pack("<I", 0xEA0004AC), "append stub not as expected"
    assert d[0x73FDD:0x73FE1] == b"hevc" and d[0x73F79:0x73F82] == b"altScreen"
    assert not any(d[CAVE:CAVE + 4 * NW])
    for off, b in patches():
        d[off:off + len(b)] = b
    open(a, "wb").write(d)
    print(f"patched {a}: hevc added to the SETUP feature list (cave {CAVE:#x}, site {SITE:#x})")


if __name__ == "__main__":
    main(sys.argv[1])
