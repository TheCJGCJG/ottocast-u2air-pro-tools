#!/usr/bin/env python3
"""Make lylinkapp show the cluster page URL that the *car* asked for.

usage: patch_showui_passthrough.py <path/to/lylinkapp>

Firmware 2702 / 26102316 only. Background (docs/working-notes/research-notes.md): the car sends a showUI
command naming the cluster page and its options, e.g.
    maps:/car/instrumentcluster?showCompass=user&showETA=yes&showSpeedLimit=no
rcpservice forwards it to lylinkapp as command 0x2027 with the payload
"<display uuid>|<url>\\0". lylinkapp reads the payload and then ignores it: it always
asks the phone for the fixed page "maps:/car/instrumentcluster", so the car's
options (showETA=yes in particular) never reach the phone.

This patch redirects the one instruction that forms the URL argument (0x22a54,
`add r2, pc, r2`) to a cave that scans the payload for '|' and, if the text after it
starts with 'm' (maps:...) and the payload is 2..255 bytes, passes that text;
otherwise it passes the original fixed URL. rcpservice's sender (0x1c020) copies the NUL but
sends a length of len(uuid)+1+len(url), one short, so the cave writes the NUL itself at
buf[len] (the buffer takes 428 bytes in another handler). The first build required a NUL
as the last payload byte, so it always fell back to the fixed URL (car test 2026-12-06). Then it makes the
original call (index 1) and returns to the dispatch loop. Only r1, r2, r3 and r12
are touched; r0 (the getter result the call needs) and r7 (payload length) are kept.

Cave: 23 words at 0x32d5c, in the 676 zero bytes between the end of the first r-x segment and
the next segment's file offset; like patch_capture_alt1.py this extends that segment's
filesz/memsz to 0x23000 so the gap is mapped. (The small padding at 0x312ec is already used by
patch_log_to_stderr.py.) Do not combine with patch_capture_alt1.py or patch_dual_cluster.py.
Every offset and expected word is checked first; on any mismatch nothing is written.
"""
import struct
import sys

BASE = 0x10000                      # file offset = va - BASE in the main segment
WRAPPER, LOOP = 0x1E004, 0x227A8
SITE = 0x22A54                      # `add r2, pc, r2`
LIT_LDR = 0x22A48                   # `ldr r2, [pc, #0x444]` -> literal at 0x22E94
LIT_VA = 0x22E94
SEG_PH_INDEX, E_PHOFF = 3, 52
OLD_END, NEW_END = 0x22D5C, 0x23000     # segment end (file offset == va - BASE) before/after
CAVE_VA = OLD_END + BASE

# Hand-checked A32 (assembled with clang, disassembly in comments). Words 20, 21, 22 are
# filled in below (bl wrapper, b loop, PIC literal for the fixed URL).
CODE = [
    0xE59F2050,  # 00 ldr   r2, [pc, #0x50]      -> word 22
    0xE08F2002,  # 01 add   r2, pc, r2           r2 = fixed URL
    0xE2473002,  # 02 sub   r3, r7, #2
    0xE35300FD,  # 03 cmp   r3, #253             length must be 2..255
    0x8A00000C,  # 04 bhi   done
    0xE28D1F9D,  # 05 add   r1, sp, #628         payload buffer
    0xE081C007,  # 06 add   r12, r1, r7          end
    0xE3A03000,  # 07 mov   r3, #0
    0xE5CC3000,  # 08 strb  r3, [r12]            NUL-terminate: the sender's length excludes the NUL
    0xE1A00000,  # 09 nop   (mov r0, r0)
    0xE151000C,  # 10 L: cmp r1, r12
    0x2A000005,  # 11 bhs   done
    0xE4D13001,  # 12 ldrb  r3, [r1], #1
    0xE353007C,  # 13 cmp   r3, #'|'
    0x1AFFFFFA,  # 14 bne   L
    0xE5D13000,  # 15 ldrb  r3, [r1]
    0xE353006D,  # 16 cmp   r3, #'m'             url starts "maps:"
    0x01A02001,  # 17 moveq r2, r1
    0xE3A03001,  # 18 done: mov r3, #1
    0xE1A01003,  # 19 mov   r1, r3               display index 1
]
NWORDS = 23


def b(addr, target, link=False):
    off = (target - (addr + 8)) >> 2
    assert (target - (addr + 8)) % 4 == 0 and -(1 << 23) <= off < (1 << 23)
    return (0xEB000000 if link else 0xEA000000) | (off & 0xFFFFFF)


def build_cave(fixed_url_va):
    words = list(CODE)
    words.append(b(CAVE_VA + 4 * 20, WRAPPER, True))
    words.append(b(CAVE_VA + 4 * 21, LOOP))
    words.append((fixed_url_va - (CAVE_VA + 4 + 8)) & 0xFFFFFFFF)   # relative to the add at word 1
    assert len(words) == NWORDS
    return words


def main(path):
    d = bytearray(open(path, "rb").read())
    assert d[:4] == b"\x7fELF", "not an ELF file"

    def rd(va): return struct.unpack("<I", d[va - BASE:va - BASE + 4])[0]
    def wr(va, w): d[va - BASE:va - BASE + 4] = struct.pack("<I", w)

    assert rd(0x22A44) == b(0x22A44, 0x1E5F4, True), "getter call not as expected"
    assert rd(LIT_LDR) == 0xE59F2000 | 0x444, "ldr of the URL literal not as expected"
    assert rd(0x22A4C) == 0xE3A03001 and rd(0x22A50) == 0xE1A01003, "mov r3,#1 / mov r1,r3 not as expected"
    assert rd(SITE) == 0xE08F2002, "add r2,pc,r2 not as expected (already patched?)"
    assert rd(0x22A58) == b(0x22A58, WRAPPER, True) and rd(0x22A5C) == b(0x22A5C, LOOP), "tail not as expected"
    fixed = (rd(LIT_VA) + SITE + 8) & 0xFFFFFFFF      # the original `add r2, pc, r2` at SITE
    s = bytes(d[fixed - BASE:fixed - BASE + 28])
    assert s == b"maps:/car/instrumentcluster\x00", f"fixed URL is not the stock string: {s!r}"
    ph = E_PHOFF + 32 * SEG_PH_INDEX
    seg = struct.unpack("<8I", d[ph:ph + 32])
    assert (seg[0], seg[1], seg[2], seg[4], seg[5], seg[6]) == (1, 0, BASE, OLD_END, OLD_END, 5), "segment 3 is not as expected"
    assert not any(d[OLD_END:NEW_END]), "gap is not all zero"
    assert CAVE_VA - BASE + 4 * NWORDS <= NEW_END

    for i, w in enumerate(build_cave(fixed)):
        wr(CAVE_VA + 4 * i, w)
    struct.pack_into("<II", d, ph + 16, NEW_END, NEW_END)         # filesz, memsz
    wr(SITE, b(SITE, CAVE_VA))
    open(path, "wb").write(d)
    print(f"patched {path}: cave {CAVE_VA:#x}..{CAVE_VA + 4 * NWORDS:#x}, site {SITE:#x}, fixed url at {fixed:#x}")


if __name__ == "__main__":
    main(sys.argv[1])
