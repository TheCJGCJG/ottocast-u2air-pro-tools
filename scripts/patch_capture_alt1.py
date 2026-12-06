#!/usr/bin/env python3
"""Make lylinkapp append the second display's H.264 stream to files in /tmp.

usage: patch_capture_alt1.py <path/to/lylinkapp>        (needs clang with the ARM target)

Firmware 2702 / 26102316 only; EXPERIMENTAL. lylinkapp receives the phone's video
for the alt (cluster) display in two plain functions:

    _altPlayer1ProcessCodecFrame(ctx, data, len, pts, cb)   0x1aec0   SPS/PPS etc.
    _altPlayer1ProcessFrame     (ctx, data, len, pts, cb)   0x1b070   one frame

(data and len arrive in r1 and r2). This patch replaces the first instruction of
each (`push {r4-r10,lr}`) with a branch to a stub that runs that push, appends
`[u32 len][data]` to /tmp/alt1.codec or /tmp/alt1.cap (open O_APPEND/write/close,
registers r0-r8 preserved), and resumes at the second instruction. Only frames
over 0x7000 bytes (key frames, mostly) are recorded from ProcessFrame: the
adapter's persistent storage is only ~1.4 MB, so lycapture.sh keeps just a small
rotating window of them.

Space: the file has 676 zero bytes between the end of the first PT_LOAD segment
(0x22d5c) and the next one's file offset (0x23000). The patch extends that
segment's filesz/memsz to 0x23000 so the gap is mapped (r-x) and puts the code
there. Nothing else in the binary moves. The assembly is built with clang and
placed with absolute branch targets computed here; read it back with
`objdump -d --triple=armv7`.
"""
import os
import struct
import subprocess
import sys
import tempfile

BASE = 0x10000                       # file offset = va - BASE in segment 3
SEG_PH_INDEX, E_PHOFF = 3, 52
OLD_END, NEW_END = 0x22D5C, 0x23000  # segment end before/after (file offset == va - BASE)
CAVE = OLD_END + BASE
OPEN, WRITE, CLOSE = 0x13E94, 0x142E4, 0x14344      # PLT stubs
FRAME, CODEC = 0x1B070, 0x1AEC0
PUSH = 0xE92D47F0                                   # push {r4-r10, lr}
MIN_FRAME = 0x7000


def b_word(addr, target, link=False, cond=0xE):
    d = target - (addr + 8)
    assert d % 4 == 0 and -(1 << 25) <= d < (1 << 25)
    return (cond << 28) | (0x0B000000 if link else 0x0A000000) | ((d >> 2) & 0xFFFFFF)


# (label, asm template). {X} = absolute address of label X; `. + N` is computed per line.
PROG = [
    ("stubF", "push_orig"),
    (None, f"cmp r2, #{MIN_FRAME:#x}"),
    (None, "add r12, pc, #{OFF:pathF}"),
    (None, "blhi {common}"),
    (None, "b {FRAME_RET}"),
    ("stubC", "push_orig"),
    (None, "add r12, pc, #{OFF:pathC}"),
    (None, "bl {common}"),
    (None, "b {CODEC_RET}"),
    ("common", "stmfd sp!, {r0-r8, lr}"),
    (None, "mov r4, r1"),
    (None, "mov r5, r2"),
    (None, "mov r0, r12"),
    (None, "mov r1, #0x400"),
    (None, "orr r1, r1, #0x41"),          # O_WRONLY | O_CREAT | O_APPEND
    (None, "mov r2, #0x1a4"),             # 0644
    (None, "bl {OPEN}"),
    (None, "cmp r0, #0"),
    (None, "ldmfdlt sp!, {r0-r8, pc}"),   # open failed: resume untouched
    (None, "mov r7, r0"),
    (None, "sub sp, sp, #8"),
    (None, "str r5, [sp]"),
    (None, "mov r0, r7"),
    (None, "mov r1, sp"),
    (None, "mov r2, #4"),
    (None, "bl {WRITE}"),
    (None, "add sp, sp, #8"),
    (None, "mov r0, r7"),
    (None, "mov r1, r4"),
    (None, "mov r2, r5"),
    (None, "bl {WRITE}"),
    (None, "mov r0, r7"),
    (None, "bl {CLOSE}"),
    (None, "ldmfd sp!, {r0-r8, pc}"),
    ("pathF", ".asciz \"/tmp/alt1.cap\""),
    ("pathC", ".asciz \"/tmp/alt1.codec\""),
]


def build():
    # pass 1: addresses
    addr, labels, rows = CAVE, {}, []
    for label, text in PROG:
        if label:
            labels[label] = addr
        if text.startswith(".asciz"):
            s = text.split('"')[1].encode() + b"\0"
            rows.append((addr, "data", s)); addr += (len(s) + 3) & ~3
        else:
            rows.append((addr, "ins", text)); addr += 4
    end = addr
    assert end <= NEW_END + BASE, f"cave needs {end - CAVE} bytes, only {NEW_END - OLD_END} available"
    ext = dict(OPEN=OPEN, WRITE=WRITE, CLOSE=CLOSE, FRAME_RET=FRAME + 4, CODEC_RET=CODEC + 4, **labels)
    # pass 2: assembly text
    lines = [".arm", ".text"]
    for a, kind, text in rows:
        if kind == "data":
            lines.append(".asciz \"" + text[:-1].decode() + "\"")
            lines.append(".balign 4")
            continue
        if text == "push_orig":
            lines.append("push {r4-r10, lr}")
            continue
        t = text
        while "{OFF:" in t:
            i = t.index("{OFF:"); j = t.index("}", i)
            tgt = labels[t[i + 5:j]]
            off = tgt - (a + 8)
            assert 0 <= off < 1024 and off % 4 == 0
            t = t[:i] + str(off) + t[j + 1:]
        if t.startswith(("bl ", "blhi ", "b ")):
            op, tgt = t.split(" ", 1)
            tgt = tgt.strip("{}")
            t = f"{op} . + {ext[tgt] - a:#x}" if ext[tgt] >= a else f"{op} . - {a - ext[tgt]:#x}"
        lines.append(t)
    src = "\n".join(lines) + "\n"
    with tempfile.TemporaryDirectory() as td:
        s, o = os.path.join(td, "c.s"), os.path.join(td, "c.o")
        open(s, "w").write(src)
        subprocess.run(["clang", "--target=armv7-none-eabi", "-c", s, "-o", o], check=True)
        code = text_section(open(o, "rb").read())
    assert len(code) == end - CAVE, (len(code), end - CAVE)
    return code, labels, src


def text_section(elf):
    shoff, shentsize, shnum, shstrndx = struct.unpack("<I", elf[32:36])[0], *struct.unpack("<HHH", elf[46:52])
    sh = lambda i: struct.unpack("<10I", elf[shoff + i * shentsize:shoff + i * shentsize + 40])
    stroff = sh(shstrndx)[4]
    for i in range(shnum):
        name, _, _, _, off, size, *_ = sh(i)
        n = elf[stroff + name:elf.index(b"\0", stroff + name)]
        if n == b".text":
            return elf[off:off + size]
    raise SystemExit("no .text in object")


def main():
    path = sys.argv[1]
    d = bytearray(open(path, "rb").read())
    assert d[:4] == b"\x7fELF", "not an ELF file"
    ph = E_PHOFF + 32 * SEG_PH_INDEX
    p_type, p_off, p_va, _, p_filesz, p_memsz, p_flags, _ = struct.unpack("<8I", d[ph:ph + 32])
    assert (p_type, p_off, p_va, p_filesz, p_memsz, p_flags) == (1, 0, BASE, OLD_END, OLD_END, 5), "segment 3 is not as expected"
    rd = lambda va: struct.unpack("<I", d[va - BASE:va - BASE + 4])[0]
    assert rd(FRAME) == PUSH and rd(CODEC) == PUSH, "entry instructions are not as expected"
    assert not any(d[OLD_END:NEW_END]), "gap is not all zero"
    code, labels, src = build()
    d[OLD_END:OLD_END + len(code)] = code
    struct.pack_into("<II", d, ph + 16, NEW_END, NEW_END)         # filesz, memsz
    struct.pack_into("<I", d, FRAME - BASE, b_word(FRAME, labels["stubF"]))
    struct.pack_into("<I", d, CODEC - BASE, b_word(CODEC, labels["stubC"]))
    open(path, "wb").write(d)
    print(f"patched {path}: {len(code)} bytes at {CAVE:#x}, segment 3 end {OLD_END + BASE:#x} -> {NEW_END + BASE:#x}, "
          f"hooks {FRAME:#x} -> {labels['stubF']:#x}, {CODEC:#x} -> {labels['stubC']:#x}")


if __name__ == "__main__":
    main()
