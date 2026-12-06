#!/usr/bin/env python3
"""Add an "HEVC video" row to the adapter's web UI settings page.

usage: patch_webui_hevc.py <path/to/ota/www/index.html>

Adds a row under GPS that shows and toggles /cgi-bin/hevc.cgi (payload/hevc.cgi). Three edits at
fixed anchors; if any anchor is missing or appears more than once nothing is written.
"""
import sys

CELL_ANCHOR = '''			<div class="weui-cell__ft" id="gps"></div>
		</a>
'''
CELL = '''		<a class="weui-cell weui-cell_access" id="div_hevc" href="javascript:hevcToggle();">
			<div class="weui-cell__bd"><p>HEVC video (experimental)</p></div>
			<div class="weui-cell__ft" id="hevc">...</div>
		</a>
'''
LOAD_ANCHOR = '\t\t\tsetIndex(j.gps, "gps");\n'
LOAD = '\t\t\thevcLoad();\n'
FUNC_ANCHOR = '\tfunction onUpdate() {\n'
FUNCS = '''	function hevcShow(on) {
		var e = document.getElementById('hevc');
		if (e) e.textContent = on ? 'On' : 'Off';
	}
	function hevcLoad() {
		fetch('/cgi-bin/hevc.cgi').then(r => r.json()).then(j => hevcShow(j.hevc)).catch(e => console.log(e));
	}
	function hevcToggle() {
		var e = document.getElementById('hevc');
		var on = e && e.textContent == 'On';
		if (!on && !confirm('Experimental. If the car cannot decode HEVC its screens may stay blank; switch this back to Off here (join the adapter Wi-Fi) if so. Takes effect after the adapter is power-cycled. Turn on?')) return;
		fetch('/cgi-bin/hevc.cgi?set=' + (on ? 0 : 1)).then(r => r.json()).then(j => hevcShow(j.hevc)).catch(e => alert(e.message));
	}
'''
EDITS = [(CELL_ANCHOR, CELL_ANCHOR + CELL), (LOAD_ANCHOR, LOAD_ANCHOR + LOAD), (FUNC_ANCHOR, FUNCS + FUNC_ANCHOR)]

path = sys.argv[1]
s = open(path, encoding="utf-8", newline="").read()     # keep the page's own line endings (CRLF)
if "\r\n" in s:
    EDITS = [(o.replace("\n", "\r\n"), n.replace("\n", "\r\n")) for o, n in EDITS]
for old, _ in EDITS:
    assert s.count(old) == 1, f"anchor not found exactly once: {old.strip()[:50]!r}"
assert "hevcToggle" not in s, "already patched"
for old, new in EDITS:
    s = s.replace(old, new, 1)
open(path, "w", encoding="utf-8", newline="").write(s)
print(f"patched {path}: HEVC row added ({len(EDITS)} edits)")
