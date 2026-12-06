"""Shared helpers for the ARM analysis scripts (ELF segment mapping, objdump parsing)."""
import re
import struct
import subprocess


def load_elf(path):
    d = open(path, "rb").read()
    assert d[:4] == b"\x7fELF" and d[4] == 1 and d[5] == 1, "expected 32-bit little-endian ELF"
    phoff = struct.unpack("<I", d[28:32])[0]
    phentsize, phnum = struct.unpack("<HH", d[42:46])
    loads = []
    for i in range(phnum):
        t, off, va, _pa, fsz, _msz, fl, _al = struct.unpack("<8I", d[phoff + i * phentsize:phoff + (i + 1) * phentsize])
        if t == 1:
            loads.append((va, off, fsz, fl))
    return d, loads


def va2off(loads, v):
    for va, off, sz, _fl in loads:
        if va <= v < va + sz:
            return off + (v - va)


def disassemble(path):
    """Return [(address, text)] for every instruction objdump finds in code sections."""
    out = subprocess.run(["objdump", "-d", "--triple=armv7", path], capture_output=True, text=True).stdout
    ins = []
    for line in out.splitlines():
        m = re.match(r"\s*([0-9a-f]+):\s+[0-9a-f]{8}\s+(.*)", line)
        if m:
            ins.append((int(m.group(1), 16), m.group(2).strip()))
    return ins


def string_pointers(d, loads, ins):
    """Yield (instruction address, pointed-to address) for PIC literal loads and movw/movt pairs."""
    for i, (a, t) in enumerate(ins):
        m = re.match(r"ldr\s+(r\d+|lr), \[pc, #(-?0x[0-9a-f]+|-?\d+)\]", t)
        if m:
            o = va2off(loads, a + 8 + int(m.group(2), 0))
            if o is None or o + 4 > len(d):
                continue
            v = struct.unpack("<I", d[o:o + 4])[0]
            for j in range(i + 1, min(i + 10, len(ins))):
                aa, tt = ins[j]
                m2 = re.match(r"add\s+(r\d+|lr), pc, (r\d+|lr)", tt)
                if m2 and m2.group(1) == m.group(1):
                    yield a, (v + aa + 8) & 0xFFFFFFFF
                    break
        m = re.match(r"movw\s+(r\d+), #(0x[0-9a-f]+|\d+)", t)
        if m and i + 1 < len(ins):
            m2 = re.match(r"movt\s+(r\d+), #(0x[0-9a-f]+|\d+)", ins[i + 1][1])
            if m2 and m2.group(1) == m.group(1):
                yield a, (int(m2.group(2), 0) << 16) | int(m.group(2), 0)
