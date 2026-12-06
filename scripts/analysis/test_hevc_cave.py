"""Emulate the caves from patch_hevc_feature.py (needs `pip install unicorn`).

usage: python test_hevc_cave.py <patched libwcarplay_new.so>
access() and the original helper are stubbed; checks results, preserved registers and stack balance.
"""
import struct
import sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *

d = open(sys.argv[1], "rb").read()[:0x1D1BFC]
CAVE, ACCESS, HELPER, SENT = 0x18B128, 0x63B4, 0xFAEFC, 0x7000000
bad = 0


def run(entry, regs, access_ret):
    mu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    mu.mem_map(0, 0x200000)
    mu.mem_write(0, d)
    mu.mem_map(0x6000000, 0x10000)
    mu.mem_map(SENT, 0x1000)
    mu.mem_write(SENT, struct.pack("<I", 0xE320F000) * 4)
    seen = {}

    def stub(uc, addr, size, _):
        if addr == ACCESS:
            seen["path"] = bytes(uc.mem_read(uc.reg_read(UC_ARM_REG_R0), 13))
            seen["sp_mod8"] = uc.reg_read(UC_ARM_REG_SP) % 8
            uc.reg_write(UC_ARM_REG_R0, access_ret & 0xFFFFFFFF)
            for r in (UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R12):
                uc.reg_write(r, 0xDEAD0000)                      # access clobbers these
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
        elif addr == HELPER:
            uc.reg_write(UC_ARM_REG_R0, 7)
            uc.reg_write(UC_ARM_REG_R3, 0xBEEF)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
    mu.hook_add(UC_HOOK_CODE, stub, begin=0, end=0x200000)
    sp = 0x6008000
    for k, v in regs.items():
        mu.reg_write(k, v)
    mu.reg_write(UC_ARM_REG_SP, sp)
    mu.reg_write(UC_ARM_REG_LR, SENT)
    mu.emu_start(entry, SENT, count=200)
    return mu, seen, sp


def check(name, cond):
    global bad
    print(("ok   " if cond else "FAIL ") + name)
    bad += not cond


base = {UC_ARM_REG_R0: 5, UC_ARM_REG_R1: 0x11, UC_ARM_REG_R2: 0x22, UC_ARM_REG_R3: 0x33,
        UC_ARM_REG_R12: 0x44, UC_ARM_REG_R4: 0x1234, UC_ARM_REG_R8: 0}
for ret, label in ((0, "file exists"), (-1, "no file")):
    mu, seen, sp = run(CAVE, dict(base), ret)
    g = lambda r: mu.reg_read(r)
    check(f"r8 cave, {label}: r8 = {1 if ret == 0 else 5}", g(UC_ARM_REG_R8) == (1 if ret == 0 else 5))
    check(f"r8 cave, {label}: r0-r3, r12, r4 kept, sp balanced",
          [g(UC_ARM_REG_R0), g(UC_ARM_REG_R1), g(UC_ARM_REG_R2), g(UC_ARM_REG_R3), g(UC_ARM_REG_R12), g(UC_ARM_REG_R4), g(UC_ARM_REG_SP)]
          == [5, 0x11, 0x22, 0x33, 0x44, 0x1234, sp])
    check(f"r8 cave, {label}: access('/tmp/ly_hevc'), sp 8-aligned", seen["path"] == b"/tmp/ly_hevc\0" and seen["sp_mod8"] == 0)
    mu, seen, sp = run(CAVE + 36, dict(base), ret)
    g = lambda r: mu.reg_read(r)
    check(f"call cave, {label}: r0 = {1 if ret == 0 else 7}", g(UC_ARM_REG_R0) == (1 if ret == 0 else 7))
    check(f"call cave, {label}: r1, r4 kept, sp balanced", [g(UC_ARM_REG_R1), g(UC_ARM_REG_R4), g(UC_ARM_REG_SP)] == [0x11, 0x1234, sp])
    check(f"call cave, {label}: access('/tmp/ly_hevc'), sp 8-aligned", seen["path"] == b"/tmp/ly_hevc\0" and seen["sp_mod8"] == 0)
# strip cave: H.264 (flag 0) drops the 94-byte atom header, HEVC (flag 1) keeps the whole atom
for flag, want in ((0, (1094, 140)), (1, (1000, 234))):
    regs = dict(base)
    regs[UC_ARM_REG_R1], regs[UC_ARM_REG_R2], regs[UC_ARM_REG_R11] = 1000, 234, 0x6004000
    # run() maps 0x6000000..0x6010000; put the stream object's flag byte at obj + 0x34
    m = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    m.mem_map(0, 0x200000); m.mem_write(0, d)
    m.mem_map(0x6000000, 0x10000); m.mem_map(SENT, 0x1000)
    m.mem_write(SENT, struct.pack("<I", 0xE320F000) * 4)
    m.mem_write(0x6004000 + 0x34, bytes([flag]))
    for k, v in regs.items():
        m.reg_write(k, v)
    m.reg_write(UC_ARM_REG_SP, 0x6008000); m.reg_write(UC_ARM_REG_LR, SENT)
    m.emu_start(CAVE + 92, SENT, count=50)
    got = (m.reg_read(UC_ARM_REG_R1), m.reg_read(UC_ARM_REG_R2))
    check(f"strip cave, HEVC byte {flag}: r1, r2 = {want}", got == want)
    check(f"strip cave, HEVC byte {flag}: r0, r4, r11, sp kept",
          [m.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R4, UC_ARM_REG_R11, UC_ARM_REG_SP)] == [5, 0x1234, 0x6004000, 0x6008000])
sys.exit(bad)
