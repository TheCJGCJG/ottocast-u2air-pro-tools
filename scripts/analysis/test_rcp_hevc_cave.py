"""Unicorn test of the librcarplay cave from patch_rcp_hevc.py. usage: test_rcp_hevc_cave.py <patched librcarplay.so>"""
import sys
from unicorn import *
from unicorn.arm_const import *
d = open(sys.argv[1], "rb").read()
mu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
mu.mem_map(0, 0x100000); mu.mem_write(0, d[:0x7a000])
mu.mem_map(0x7000000, 0x10000)
calls = []
def hook(uc, a, s, u):
    r0, r1 = uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1)
    calls.append((r0, bytes(uc.mem_read(r1, 12)).split(b"\0")[0]))
    uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))     # the real append returns to its caller
mu.hook_add(UC_HOOK_CODE, hook, begin=0x91C8, end=0x91C8)
R6, R7 = 0x73CF7, 0x1234
mu.reg_write(UC_ARM_REG_R6, R6); mu.reg_write(UC_ARM_REG_R7, R7)
mu.reg_write(UC_ARM_REG_R0, R7); mu.reg_write(UC_ARM_REG_R1, R6 + 642)    # as at the site: the altScreen append
mu.reg_write(UC_ARM_REG_SP, 0x7008000); mu.reg_write(UC_ARM_REG_LR, 0x50610)
mu.emu_start(0x5060C, 0x50610, count=50)
ok = calls == [(R7, b"altScreen"), (R7, b"hevc")] and mu.reg_read(UC_ARM_REG_SP) == 0x7008000 and mu.reg_read(UC_ARM_REG_R6) == R6 and mu.reg_read(UC_ARM_REG_R7) == R7
print("ok  " if ok else "FAIL", calls)
sys.exit(not ok)
