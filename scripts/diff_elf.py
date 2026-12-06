#!/usr/bin/env python3
"""Show exactly which bytes differ between two same-size files, as address ranges.

usage: diff_elf.py <original> <patched> [base-va]   (base-va default 0x10000, the
main segment's load address in the 2702 binaries, so file offset + base = va)
Use after building a patch: the output should be nothing but the bytes you meant to change.
"""
import sys

a, b = open(sys.argv[1], "rb").read(), open(sys.argv[2], "rb").read()
base = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0x10000
assert len(a) == len(b), f"sizes differ: {len(a)} vs {len(b)}"
runs = []
for i in range(len(a)):
    if a[i] != b[i]:
        if runs and i == runs[-1][1] + 1:
            runs[-1][1] = i
        else:
            runs.append([i, i])
print(f"{sum(e - s + 1 for s, e in runs)} bytes changed in {len(runs)} runs")
for s, e in runs:
    print(f"  va {s + base:#x}-{e + base:#x} ({e - s + 1} bytes)  {a[s:e + 1][:16].hex()} -> {b[s:e + 1][:16].hex()}")
