#!/usr/bin/env python3
"""Declare a two-stream instrument cluster (map + instruction card) in lylinkapp.

usage: patch_dual_cluster.py <path/to/lylinkapp>

Firmware 2702 / 26102316 only; EXPERIMENTAL. Apple's cluster model is two parallel video
streams, a map and an instruction card, with the vehicle choosing what each shows. The
CarPlay library supports that (supports.enabledFeatures.altScreen.stream2, altPlayer2,
ShowUI display index 2) but lylinkapp builds the library's display configuration with the
second cluster display zeroed, so the phone is only ever offered one cluster stream.

This patch (all code and strings go into the 676 zero bytes after the first PT_LOAD
segment, which it extends, like patch_capture_alt1.py; do not combine with that patch):

 1. Config: the `bl memset` that zeroes the alt2 block (0x1d850) becomes a call to a cave that
    runs memset and then copies the six alt1 words (enable, fps, width/height pixels,
    width/height mm) over the alt2 block, so stream 2 mirrors stream 1's geometry.
 2. Pages: the cluster show request (display index 1) asks for
    maps:/car/instrumentcluster/map instead of the generic page, and the show/hide handlers
    additionally show/hide maps:/car/instrumentcluster/instructioncard on index 2.

Every instruction touched is checked first; the script refuses to modify any other build.
"""
import struct
import sys

BASE = 0x10000
OLD_END, NEW_END = 0x22D5C, 0x23000          # file offsets; VA = off + BASE
SEG_PH_INDEX, E_PHOFF = 3, 52
MEMSET_PLT, MEMSET_CALL = 0x14440, 0x1D850
ALT1, ALT2 = 0x254, 0x26C                    # sp offsets of the alt1 / alt2 config words
GETTER, WRAPPER, LOOP = 0x1E5F4, 0x1E004, 0x227A8
SHOW_SITE, HIDE_SITE = 0x22A5C, 0x22D28
SHOW_ORIG, HIDE_ORIG = 0xEAFFFF51, 0xEAFFFE9E
URL1_LIT_OFF, URL1_LIT_ORIG, URL1_ADD_VA = 0x12E94, 0xCF20, 0x22A54
MAP_URL = b"maps:/car/instrumentcluster/map\0"
CARD_URL = b"maps:/car/instrumentcluster/instructioncard\0"


def b(addr, target, link=False):
    d = target - (addr + 8)
    assert d % 4 == 0 and -(1 << 25) <= d < (1 << 25)
    return (0xEB000000 if link else 0xEA000000) | ((d >> 2) & 0xFFFFFF)


def ldr_sp(rt, off):   # ldr rt, [sp, #off]
    assert 0 <= off < 4096
    return 0xE59D0000 | (rt << 12) | off


def str_sp(rt, off):   # str rt, [sp, #off]
    assert 0 <= off < 4096
    return 0xE58D0000 | (rt << 12) | off


def main():
    path = sys.argv[1]
    d = bytearray(open(path, "rb").read())
    assert d[:4] == b"\x7fELF", "not an ELF file"
    rd = lambda va: struct.unpack("<I", d[va - BASE:va - BASE + 4])[0]
    wr = lambda va, w: d.__setitem__(slice(va - BASE, va - BASE + 4), struct.pack("<I", w))

    ph = E_PHOFF + 32 * SEG_PH_INDEX
    p_type, p_off, p_va, _, p_filesz, p_memsz, p_flags, _ = struct.unpack("<8I", d[ph:ph + 32])
    assert (p_type, p_off, p_va, p_filesz, p_memsz, p_flags) == (1, 0, BASE, OLD_END, OLD_END, 5), "segment 3 is not as expected"
    assert not any(d[OLD_END:NEW_END]), "gap is not all zero (another patch already uses it)"

    # --- pre-checks
    assert rd(MEMSET_CALL) == b(MEMSET_CALL, MEMSET_PLT, True), "memset call not as expected"
    # r0=sp+620 (0x26c), r1=0, r2=128 are set at 0x1d820-0x1d828; the stores in between fill alt1 at sp+0x254..0x268
    assert (rd(0x1D820), rd(0x1D824), rd(0x1D828)) == (0xE3A02080, 0xE3A01000, 0xE28D0F9B), "memset arguments not as expected"
    assert rd(0x1D844) == str_sp(6, 0x254) and rd(0x1D848) == str_sp(9, 0x258), "alt1 config stores not as expected"
    assert rd(0x1D834) == str_sp(14, 0x25C) and rd(0x1D84C) == str_sp(11, 0x260), "alt1 size stores not as expected"
    assert rd(0x1D83C) == str_sp(12, 0x264) and rd(0x1D840) == str_sp(3, 0x268), "alt1 phys stores not as expected"
    assert rd(SHOW_SITE) == SHOW_ORIG and rd(HIDE_SITE) == HIDE_ORIG, "dispatch branches are not as expected"
    assert rd(0x22A58) == b(0x22A58, WRAPPER, True) and rd(0x22D24) == b(0x22D24, WRAPPER, True)
    assert rd(0x22A44) == b(0x22A44, GETTER, True) and rd(0x22D14) == b(0x22D14, GETTER, True)
    assert rd(URL1_LIT_OFF + BASE) == URL1_LIT_ORIG, "idx-1 URL literal is not as expected"

    # --- layout in the gap
    cave1 = OLD_END + BASE                       # config cave
    n1 = 15 * 4
    cave2 = cave1 + n1                           # second show/hide cave (0x30 bytes)
    map_va = cave2 + 0x30
    card_va = map_va + len(MAP_URL)
    end = card_va + len(CARD_URL)
    assert end <= NEW_END + BASE, "does not fit"

    # 1. alt2 config cave: str lr,[sp,#-4]! ; bl memset ; copy 6 words ; ldr pc,[sp],#4
    code1 = [0xE52DE004, b(cave1 + 4, MEMSET_PLT, True)]
    for i in range(6):
        code1.append(ldr_sp(1, ALT1 + 4 * i + 4))     # +4: the str above moved sp
        code1.append(str_sp(1, ALT2 + 4 * i + 4))
    code1.append(0xE49DF004)
    assert len(code1) == 15
    for i, w in enumerate(code1):
        wr(cave1 + 4 * i, w)
    wr(MEMSET_CALL, b(MEMSET_CALL, cave1, True))

    # 2. second show/hide cave (same logic as patch_second_display.py)
    SHOW, HIDE, TAIL, LIT = cave2, cave2 + 0x14, cave2 + 0x20, cave2 + 0x2C
    add_va = cave2 + 0x0C
    code2 = {
        SHOW + 0x00: b(SHOW, GETTER, True),
        SHOW + 0x04: 0xE59F2000 | (LIT - (SHOW + 0x04 + 8)),
        SHOW + 0x08: 0xE3A03001,
        SHOW + 0x0C: 0xE08F2002,
        SHOW + 0x10: b(SHOW + 0x10, TAIL),
        HIDE + 0x00: b(HIDE, GETTER, True),
        HIDE + 0x04: 0xE3A03000,
        HIDE + 0x08: 0xE3A02000,
        TAIL + 0x00: 0xE3A01002,
        TAIL + 0x04: b(TAIL + 4, WRAPPER, True),
        TAIL + 0x08: b(TAIL + 8, LOOP),
        LIT: (card_va - (add_va + 8)) & 0xFFFFFFFF,
    }
    for va, w in code2.items():
        wr(va, w)
    wr(SHOW_SITE, b(SHOW_SITE, SHOW))
    wr(HIDE_SITE, b(HIDE_SITE, HIDE))

    # strings, and the idx-1 URL
    d[map_va - BASE:map_va - BASE + len(MAP_URL)] = MAP_URL
    d[card_va - BASE:card_va - BASE + len(CARD_URL)] = CARD_URL
    wr(URL1_LIT_OFF + BASE, (map_va - (URL1_ADD_VA + 8)) & 0xFFFFFFFF)

    struct.pack_into("<II", d, ph + 16, NEW_END, NEW_END)
    open(path, "wb").write(d)
    print(f"patched {path}: alt2 config cave {cave1:#x}, show/hide cave {cave2:#x}, map url {map_va:#x}, "
          f"card url {card_va:#x}, segment end -> {NEW_END + BASE:#x}")


if __name__ == "__main__":
    main()
