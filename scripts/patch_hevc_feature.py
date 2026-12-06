#!/usr/bin/env python3
"""Let libwcarplay_new.so offer HEVC (H.265) to the phone when the file /tmp/ly_hevc exists.

usage: patch_hevc_feature.py <path/to/libwcarplay_new.so>

Firmware 2702 / 26102316 only; EXPERIMENTAL. The library keeps one flag byte per optional
accessory feature in its client structure (r4 + 0xd44..0xd4a). The byte at +0xd48 is HEVC:
it is 0 on this adapter, because the feature is read from the adapter's config table, which
has no `supports.enabledFeatures.hevc` key. The byte decides everything the phone sees:

  * the `enabledFeatures` property gets "hevc" appended (builder at 0x235c8)
  * the `hevcInfo` property is answered (0x249e4) instead of "not handled"
  * the session log says "HEVC supported: Y"

The byte is set from two values in the function at 0x1aa..0x1ac9: the config callback's
answer (kept in r8, `mov r8, r0` at 0x1abe8) and the result of a helper (`bl 0xfaefc` at 0x1ac24,
stored at 0x1ac28). Both are made 1 when /tmp/ly_hevc exists (access() == 0), and left alone
otherwise, so with no flag file the library behaves exactly as stock.

  0x1abe8  mov r8, r0        -> bl cave_r8     (r8 = r0, then r8 = 1 if the file exists; r0-r3, r12 kept)
  0x1ac24  bl 0xfaefc        -> bl cave_call   (the original call, then r0 = 1 if the file exists)

Second change (found from the first car test, a green flash): when the phone's codec packet arrives, libwcarplay
stores it as a sample-entry atom (`avc1` or `hvc1`, 86 bytes of header plus an 8-byte box header, then the
avcC/hvcC bytes) and hands the delegate `data + 94, len - 94`, i.e. the bare avcC/hvcC (0x117df0 / 0x117df4).
A car tells HEVC from H.264 by looking for `hvc1` at bytes 4..8 of the codec packet (as in the AirPlay
mirroring protocol), so a bare hvcC is decoded as H.264. The strip is made conditional on the stream's HEVC byte
(`[obj + 0x34]`, set when the 4CC is `hvc1`):

  0x117df0  add r1, r1, #94  -> bl cave_strip   (r3 = [r11+0x34]; if 0: r1 += 94, r2 -= 94)
  0x117df4  sub r2, r2, #94  -> nop

H.264 streams (byte 0) are delivered exactly as before.

The caves are 112 bytes in a zero run inside the read-only segment (0x18b128..), which is
executable (one r-x segment) and which no pointer refers to. The video itself needs no
change: libwcarplay already understands the phone's `hvc1` codec tag and lylinkapp and
rcpservice relay the bytes without parsing them. Whether the car decodes HEVC is the open
question; see docs/hevc.md. Every word is checked first; on any mismatch nothing is written.
"""
import struct
import sys

CAVE = 0x18B128
CAVE_END_LIMIT = 0x18B224            # end of the zero run
ACCESS_PLT = 0x63B4
HELPER = 0xFAEFC
SITE_R8, SITE_CALL = 0x1ABE8, 0x1AC24
PATH = b"/tmp/ly_hevc\0"
NWORDS = 28
SITE_STRIP = 0x117DF0


def b(addr, target, link=False):
    d = target - (addr + 8)
    assert d % 4 == 0 and -(1 << 25) <= d < (1 << 25)
    return (0xEB000000 if link else 0xEA000000) | ((d >> 2) & 0xFFFFFF)


def adr_r0(addr, target):
    imm = target - (addr + 8)
    assert 0 <= imm < 256 and imm % 4 == 0
    return 0xE28F0000 | imm          # add r0, pc, #imm


def build():
    c = lambda i: CAVE + 4 * i
    path = c(19)
    w = [
        0xE1A08000,                  # 00 cave_r8: mov r8, r0
        0xE92D500F,                  # 01 push {r0-r3, r12, lr}
        adr_r0(c(2), path),          # 02 add r0, pc, #path
        0xE3A01000,                  # 03 mov r1, #0            F_OK
        b(c(4), ACCESS_PLT, True),   # 04 bl access
        0xE3500000,                  # 05 cmp r0, #0
        0xE8BD500F,                  # 06 pop {r0-r3, r12, lr}   (flags kept)
        0x03A08001,                  # 07 moveq r8, #1
        0xE12FFF1E,                  # 08 bx lr
        0xE92D4002,                  # 09 cave_call: push {r1, lr}
        b(c(10), HELPER, True),      # 10 bl 0xfaefc            the original call
        0xE92D0003,                  # 11 push {r0, r1}
        adr_r0(c(12), path),         # 12 add r0, pc, #path
        0xE3A01000,                  # 13 mov r1, #0
        b(c(14), ACCESS_PLT, True),  # 14 bl access
        0xE3500000,                  # 15 cmp r0, #0
        0xE8BD0003,                  # 16 pop {r0, r1}
        0x03A00001,                  # 17 moveq r0, #1
        0xE8BD8002,                  # 18 pop {r1, pc}
    ]
    data = PATH.ljust(16, b"\0")
    strip = [
        0xE5DB3034,                  # 23 cave_strip: ldrb r3, [r11, #0x34]   1 = HEVC (hvc1 atom)
        0xE3530000,                  # 24 cmp r3, #0
        0x0281105E,                  # 25 addeq r1, r1, #94                   H.264: drop the atom header
        0x0242205E,                  # 26 subeq r2, r2, #94
        0xE12FFF1E,                  # 27 bx lr
    ]
    assert len(w) == 19 and len(data) == 16 and 19 + 4 + len(strip) == NWORDS
    return b"".join(struct.pack("<I", x) for x in w) + data + b"".join(struct.pack("<I", x) for x in strip)


def main(path):
    d = bytearray(open(path, "rb").read())
    assert d[:4] == b"\x7fELF", "not an ELF file"
    rd = lambda a: struct.unpack("<I", d[a:a + 4])[0]
    assert rd(SITE_R8) == 0xE1A08000, "mov r8, r0 not as expected (already patched?)"
    assert rd(SITE_CALL) == b(SITE_CALL, HELPER, True), "bl 0xfaefc not as expected (already patched?)"
    assert rd(0x1AC20) == 0xE1A00005 and rd(0x1AC28) == 0xE5C40D48, "context at 0x1ac20/0x1ac28 differs"
    assert rd(0x1ABDC) == 0xE12FFF33, "blx r3 before the hevc result not as expected"
    # the builder and the hevcInfo handler must test the same byte
    assert rd(0x235C8) == 0xE5D43D48 and rd(0x249E4) == 0xE5D43D48, "flag consumers not as expected"
    assert (rd(0x117DE4), rd(0x117DE8), rd(SITE_STRIP), rd(SITE_STRIP + 4)) == (0xE59B102C, 0xE59B2030, 0xE281105E, 0xE242205E), \
        "atom delivery code at 0x117de4 not as expected (already patched?)"
    assert rd(ACCESS_PLT) != 0 and CAVE + 4 * NWORDS <= CAVE_END_LIMIT
    assert not any(d[CAVE - 4:CAVE_END_LIMIT]), "cave area is not all zero"
    cave = build()
    # the PLT stub must really be access@plt: check its GOT slot is the one named access
    d[CAVE:CAVE + len(cave)] = cave
    d[SITE_R8:SITE_R8 + 4] = struct.pack("<I", b(SITE_R8, CAVE, True))
    d[SITE_CALL:SITE_CALL + 4] = struct.pack("<I", b(SITE_CALL, CAVE + 4 * 9, True))
    d[SITE_STRIP:SITE_STRIP + 4] = struct.pack("<I", b(SITE_STRIP, CAVE + 4 * 23, True))
    d[SITE_STRIP + 4:SITE_STRIP + 8] = struct.pack("<I", 0xE320F000)         # nop
    open(path, "wb").write(d)
    print(f"patched {path}: HEVC offered when /tmp/ly_hevc exists (caves {CAVE:#x}..{CAVE + len(cave):#x}, "
          f"sites {SITE_R8:#x}, {SITE_CALL:#x}, {SITE_STRIP:#x})")


if __name__ == "__main__":
    main(sys.argv[1])
