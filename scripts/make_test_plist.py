#!/usr/bin/env python3
"""Make a test head-unit info file for lylinkapp's /data/test.plist override.

usage: make_test_plist.py <captured lyHidDes.bin> <out.bin> [--cluster-properties] [dotted.key=value ...]

lylinkapp hands /tmp/lyHidDes.bin (or /data/test.plist when that exists) to the
CarPlay library as the accessory's head-unit info. The file is a 4-byte
little-endian length followed by a binary property list. This copies a captured
file and sets keys, e.g.

    make_test_plist.py lyHidDes.bin test.plist enabledFeatures.viewAreas=true

Values: true/false, integers, or strings. Intermediate dictionaries are created.
Use key:=<json> to set a structured value (list or dict), e.g. displayPanels:='[{"uid": "x"}]'.
--cluster-properties declares the type-111 display as an instrument cluster ("properties":
["Instrument Cluster", "showsInstruments"]) and adds a matching displayPanels list built from the
captured displays (Center_Display for type 110, Cluster_Display for type 111, which carries the same
properties). With the showUI pass-through patch this gives the cluster its own map and ETA cards.
The captured file contains the car's identifiers: keep inputs and outputs out of git.
"""
import json
import plistlib
import struct
import sys


def parse(v):
    if v in ("true", "false"):
        return v == "true"
    try:
        return int(v, 0)
    except ValueError:
        return v


CLUSTER_PROPS = ["Instrument Cluster", "showsInstruments"]


def cluster_properties(plist):
    """Add `properties` to the cluster display and a displayPanels list derived from the displays."""
    panels = []
    for d in plist["displays"]:
        if d["type"] == 111:
            d["properties"] = list(CLUSTER_PROPS)
    for d in plist["displays"]:
        cluster = d["type"] == 111
        panel = {"uid": "Cluster_Display" if cluster else "Center_Display",
                 "widthPixels": d["widthPixels"], "heightPixels": d["heightPixels"],
                 "widthPhysical": d["widthPhysical"], "heightPhysical": d["heightPhysical"],
                 "initialVideoStreams": [{"uuid": d["uuid"], "originXPixels": 0, "originYPixels": 0,
                                          "zIndex": 1 if cluster else 0}]}
        if cluster:
            panel["properties"] = list(CLUSTER_PROPS)
        panels.append(panel)
    assert any(d["type"] == 111 for d in plist["displays"]), "no type-111 (cluster) display in the captured file"
    plist["displayPanels"] = panels


src, dst, *sets = sys.argv[1:]
want_cluster = "--cluster-properties" in sets
sets = [x for x in sets if x != "--cluster-properties"]
raw = open(src, "rb").read()
n = struct.unpack("<I", raw[:4])[0]
plist = plistlib.loads(raw[4:4 + n])
for s in sets:
    if ":=" in s.split("=", 1)[0] + "=" and s.index(":=") < s.index("="):
        key, val = s.split(":=", 1)
        val = json.loads(val)
    else:
        key, val = s.split("=", 1)
        val = parse(val)
    node = plist
    *path, last = key.split(".")
    for p in path:
        node = node.setdefault(p, {})
    node[last] = val
if want_cluster:
    cluster_properties(plist)
body = plistlib.dumps(plist, fmt=plistlib.FMT_BINARY)
open(dst, "wb").write(struct.pack("<I", len(body)) + body)
print(f"wrote {dst}: {len(body)} byte plist, {len(sets)} key(s) set")
