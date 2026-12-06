#!/usr/bin/env python3
"""Make a shareable copy of a captured head-unit info file (lyHidDes.bin).

usage: redact_hu_info.py <captured lyHidDes.bin> <out.bin> [<out.txt>]

Keeps what describes the car model (manufacturer, model, displays, audio formats, features) and
replaces the values that identify one particular unit: the Bluetooth MAC (deviceID, bluetoothIDs)
and the session GUID (pi). Each display's UUID is replaced by a fixed placeholder (everywhere it
appears, so the touch and button descriptors still point at the right display). Untested: a car may match
its displays by those UUIDs, so if a build from a redacted file misbehaves, use your own unredacted capture.
The optional .txt is a readable dump of the result.
"""
import plistlib
import pprint
import struct
import sys

src, dst, *txt = sys.argv[1:]
raw = open(src, "rb").read()
p = plistlib.loads(raw[4:4 + struct.unpack("<I", raw[:4])[0]])
p["deviceID"] = "00:00:00:00:00:00"
p["bluetoothIDs"] = ["00:00:00:00:00:00"] * len(p.get("bluetoothIDs", [1]))
p["pi"] = "00000000-0000-0000-0000-000000000000"
swap = {d["uuid"]: "00000000-0000-0000-0000-%012d" % (i + 1) for i, d in enumerate(p.get("displays", [])) if "uuid" in d}


def walk(x):
    if isinstance(x, dict):
        return {k: walk(v) for k, v in x.items()}
    if isinstance(x, list):
        return [walk(v) for v in x]
    return swap.get(x, x) if isinstance(x, str) else x


p = walk(p)
body = plistlib.dumps(p, fmt=plistlib.FMT_BINARY)
open(dst, "wb").write(struct.pack("<I", len(body)) + body)
if txt:
    open(txt[0], "w").write(pprint.pformat(p, width=110, sort_dicts=True) + "\n")
print(f"wrote {dst}")
