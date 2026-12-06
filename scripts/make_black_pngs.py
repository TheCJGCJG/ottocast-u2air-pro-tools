#!/usr/bin/env python3
"""Write solid-black palette PNGs (8-bit, colour type 3, 1-entry palette).

usage: make_black_pngs.py <logo-dir> [name=WxH ...]

Defaults replace the three boot splash images used by firmware 2702:
800x480, 1024x480, 768x884. Stdlib only. Files are overwritten in place, so
run it on a *copy* of the extracted firmware tree, never the stock one.
"""
import struct
import sys
import zlib

DEFAULTS = {"800x480": (800, 480), "1024x480": (1024, 480), "768x884": (768, 884)}


def chunk(tag, data):
    c = struct.pack(">I", len(data)) + tag + data
    return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def black_png(w, h):
    raw = b"".join(b"\x00" + b"\x00" * w for _ in range(h))  # filter 0 + index 0
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0))
        + chunk(b"PLTE", b"\x00\x00\x00")
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    logo_dir = sys.argv[1].rstrip("/")
    targets = dict(DEFAULTS)
    if len(sys.argv) > 2:
        targets = {}
        for a in sys.argv[2:]:
            name, dims = a.split("=")
            w, h = dims.lower().split("x")
            targets[name] = (int(w), int(h))
    for name, (w, h) in targets.items():
        path = f"{logo_dir}/{name}.png"
        open(path, "wb").write(black_png(w, h))
        print("wrote", path, f"{w}x{h}")


if __name__ == "__main__":
    main()
