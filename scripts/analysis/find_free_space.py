#!/usr/bin/env python3
"""List zero-byte runs in the read-only/executable segment that nothing points into.

usage: find_free_space.py <elf> [min-length]   (default 20)
A run is reported with the pointers (PIC literals, movw/movt pairs, raw 32-bit
words) that land inside it. 'none' means it looks like unreferenced padding.
This is a heuristic, not proof: check the neighbouring bytes (the first zero is
often the NUL terminator of the string before it) before using a run.
"""
import re
import struct
import sys
from _arm import disassemble, load_elf, string_pointers

elf = sys.argv[1]
minlen = int(sys.argv[2]) if len(sys.argv) > 2 else 20
d, loads = load_elf(elf)
ins = disassemble(elf)
targets = {t for _, t in string_pointers(d, loads, ins)}
targets |= {struct.unpack("<I", d[o:o + 4])[0] for o in range(0, len(d) - 4, 4)}
for va, off, sz, fl in loads:
    if fl & 2:           # writable segment: skip
        continue
    seg = d[off:off + sz]
    for m in re.finditer(rb"\x00{%d,}" % minlen, seg):
        s, e = va + m.start(), va + m.end()
        refs = sorted(hex(t) for t in targets if s <= t < e)
        print(f"zero run va {s:#x}-{e:#x} len {e - s}  pointers into run: {refs or 'none'}")
