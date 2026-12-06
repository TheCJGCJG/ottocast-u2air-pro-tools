#!/usr/bin/env python3
"""Make lylinkapp's own log lines also appear on stderr (fd 2).

usage: patch_log_to_stderr.py <path/to/lylinkapp>

Firmware 2702 / 26102316 only; EXPERIMENTAL. lylinkapp formats each of its log
messages with vsnprintf and passes them to __android_log_write(prio, tag, msg)
from two places (0x168fc, prio 3, gated by /tmp/ly_debug; 0x1696c, prio 6).
This patch points both `bl __android_log_write@plt` at a small cave that does

    write(2, msg, strlen(msg)); write(2, "\\n", 1);

and returns. With lyLink.sh redirecting lylinkapp's stderr to /tmp/lylinkapp.log
(see hooks/capture.sh), the messages end up in that file. The
original __android_log_write call is no longer made (it is not needed).

Only the callee-saved register r4 is used (saved/restored); the cave is 68 bytes
in unreferenced zero padding. All expected instruction words are checked first.
"""
import struct
import sys

BASE = 0x10000
SITES = (0x168FC, 0x1696C)
LOG_PLT, WRITE_PLT, STRLEN_PLT = 0x14728, 0x142E4, 0x140EC
CAVE_VA, PAD_END = 0x312EC, 0x31348


def bl(addr, target):
    d = target - (addr + 8)
    assert d % 4 == 0 and -(1 << 25) <= d < (1 << 25)
    return 0xEB000000 | ((d >> 2) & 0xFFFFFF)


path = sys.argv[1]
d = bytearray(open(path, "rb").read())
assert d[:4] == b"\x7fELF", "not an ELF file"
rd = lambda va: struct.unpack("<I", d[va - BASE:va - BASE + 4])[0]
for s in SITES:
    assert rd(s) == bl(s, LOG_PLT), f"call at {s:#x} is not bl __android_log_write"

code = [
    0xE92D4010,                 # push {r4, lr}
    0xE1A04002,                 # mov  r4, r2          ; msg
    0xE1A00002,                 # mov  r0, r2
    None,                       # bl   strlen
    0xE1A02000,                 # mov  r2, r0          ; len
    0xE1A01004,                 # mov  r1, r4
    0xE3A00002,                 # mov  r0, #2          ; stderr
    None,                       # bl   write
    0xE24DD008,                 # sub  sp, sp, #8
    0xE3A0100A,                 # mov  r1, #10         ; '\n'
    0xE5CD1000,                 # strb r1, [sp]
    0xE3A00002,                 # mov  r0, #2
    0xE1A0100D,                 # mov  r1, sp
    0xE3A02001,                 # mov  r2, #1
    None,                       # bl   write
    0xE28DD008,                 # add  sp, sp, #8
    0xE8BD8010,                 # pop  {r4, pc}
]
assert CAVE_VA + 4 * len(code) <= PAD_END
assert all(x == 0 for x in d[CAVE_VA - BASE:PAD_END - BASE]), "padding is not all zero"
for i, (pltname, plt) in {3: ("strlen", STRLEN_PLT), 7: ("write", WRITE_PLT), 14: ("write", WRITE_PLT)}.items():
    code[i] = bl(CAVE_VA + 4 * i, plt)
for i, w in enumerate(code):
    d[CAVE_VA - BASE + 4 * i:CAVE_VA - BASE + 4 * i + 4] = struct.pack("<I", w)
for s in SITES:
    d[s - BASE:s - BASE + 4] = struct.pack("<I", bl(s, CAVE_VA))
open(path, "wb").write(d)
print(f"patched {path}: cave at {CAVE_VA:#x} ({4 * len(code)} bytes), sites {', '.join(hex(s) for s in SITES)}")
