#!/usr/bin/env python3
"""Find the code that references given strings in a 32-bit ARM ELF (PIC or movw/movt).

usage: xref_strings.py <elf> <substring> [<substring> ...]
Needs `objdump` with ARM support (macOS Xcode tools or LLVM). Prints, for each
substring, the string's virtual address and the addresses of instructions that
load it. Strings that are only reached through a longer format string are found
via the pointer to the start of that string, so search for a distinctive start.
"""
import sys
from _arm import disassemble, load_elf, string_pointers

elf, needles = sys.argv[1], sys.argv[2:]
d, loads = load_elf(elf)
targets = {}
for s in needles:
    o = d.find(s.encode())
    if o < 0:
        print("not found:", s)
        continue
    va = next((v + (o - f) for v, f, sz, _ in loads if f <= o < f + sz), None)
    targets[s] = va
    print(f"string {s!r} at va {va:#x}")
hits = {}
for addr, tgt in string_pointers(d, loads, disassemble(elf)):
    for s, va in targets.items():
        if va == tgt:
            hits.setdefault(s, []).append(hex(addr))
for s, a in hits.items():
    print(f"  {s!r} referenced at {a}")
