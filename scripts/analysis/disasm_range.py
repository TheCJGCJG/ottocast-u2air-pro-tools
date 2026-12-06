#!/usr/bin/env python3
"""Print instructions in an address range of a 32-bit ARM ELF.

usage: disasm_range.py <elf> <start-va> <end-va>
Works on the full objdump listing (more reliable than --start-address for .text).
Raw data (e.g. a code cave in .rodata) is shown as undecoded; use `objdump -D` for that.
"""
import sys
from _arm import disassemble

elf, lo, hi = sys.argv[1], int(sys.argv[2], 0), int(sys.argv[3], 0)
for a, t in disassemble(elf):
    if lo <= a <= hi:
        print(f"{a:#x}  {t[:110]}")
