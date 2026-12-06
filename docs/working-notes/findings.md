# Findings

> **LLM working notes.** Written by Claude (an AI assistant) while it and I worked on this adapter, mostly as a log of what
> was tried and what was learned. It's here so the dead ends are on record. Nothing in it is checked beyond what it says it
> checked, some of it is guesswork or turned out wrong, and later pages in `docs/` supersede it. Start with the README.

## USB behaviour on a Mac

Plugged into a Mac the adapter enumerates as an Apple "iPhone" (`05ac:12a8`,
PTP interface only, four USB configurations). There is no serial, storage or
network interface, so there is no firmware access over USB. Use its Wi-Fi AP.

## Boot splash

The blue splash is loose PNG files in the `customer` squashfs, copied into place
by `lyLink.sh` at boot. Replacing them with black PNGs of the same size and
format is enough. No binary patching, and the boot image has no second logo.
Result: confirmed black splash on hardware.

## Second CarPlay display (instrument cluster)

Question: with wired CarPlay the car shows a real second display on its
cluster, but through the adapter it only mirrors the main screen.

What the firmware shows (strings in the plain ELF files only):

- `libwcarplay_new.so` contains full alternate-screen support: capability keys
  `supports.enabledFeatures.altScreen.stream1`/`stream2` (width, height,
  physical size, max fps), per-display parameters `alt1Display*` and
  `alt2Display*`, `AltScreenURLs`, `altScreenSuggestUIURLs.instrumentCluster`,
  and the Maps URLs `maps:/car/instrumentcluster` (`/map`, `/instructioncard`).
- It adds alt-screen info to the head-unit displays list only when it has some
  ("add alt screen info to ... HUDisplays" versus "no altscreen info in config").
- `lylinkapp` has a video client that handles `altScreenData` ("altScreenData
  type error", "altScreenData save file end"), references `/tmp/ly_alt_screen`,
  and has `TakeScreen`/`UntakeScreen`/`cmd_init_screen` handlers plus
  alt-player keepalive functions.

So the adapter already has a pipeline for a second display: data from the car
side is saved, fed into the CarPlay head-unit info as alt1/alt2 displays, and a
second player handles the stream. That makes a plain "the adapter can only do
one stream" explanation unlikely. Whether the mirror comes from the car not
sending alt-screen data over the adapter's USB protocol, from that data being
rejected (the "type error" path), or from a setting such as the web UI's
"adaptive mode" (`display`) was not determined. Settling it needs a runtime
look (a capture of the car-side exchange, or logs from the adapter), not more
static strings.

### How the alt-screen data reaches the phone (from the exported symbols and log strings)

- `libwcarplay_new.so` exports a small API (`SetInfoFile`, `SetHUIdentInfoData`,
  `TakeScreen`, `UntakeScreen`, `SetScreenPlayerWithUuidIndex`, ...). `lylinkapp`
  imports these.
- `SetInfoFile` loads a `CarPlayHUInfo` file describing the head unit (displays,
  audio, view areas). The library logs "get huinfo from file error" if it can't,
  and "huinfo has display pannel" if it finds displays. It adds alt-screen
  entries to that display list only when it has some ("no altscreen info in
  config" otherwise).
- `lylinkapp` talks to a local command client that receives head-unit data
  (`SYSINFO`, `COMMAD_HU_SAMPLERATE`, `altScreenData`) and writes files under
  `/tmp` (`iapinfo.bin`, `ly_alt_screen`). Whatever produces that head-unit data
  lives in the sealed `lylink` container (`rcpservice`), which was not opened.

Net: the adapter-side CarPlay half is capable of a second display, but whether
it ever gets alt-screen data depends on what the car side sends it, and that
half is not visible without opening the sealed container or watching a live
session.

### "Adaptive mode" (web UI `display` setting)

- The CGI stores `display` (and `screen`, `bitrate`, `autoplay`, ...) in
  `/mnt/UDISK/cf.db`. Nothing in the plain binaries reads that file, so the
  consumer is also inside the sealed container.
- The web page shows the row (labelled "adaptive mode" in the source) only for a
  few other model codes; it is hidden for 2702. No vendor documentation or review
  describes it. Its effect is unknown, and there is no evidence it relates to the
  instrument cluster.

### Car test result and the cluster UI request (firmware `26102316`, one car)

Observed in the car through the adapter: the second (cluster) display connects,
but shows the same map at the same scale as the main screen, and no ETA / turn
cards. With a wired connection in the same car the cluster map scales
independently of the main map.

Static finding in `lylinkapp` (a plain ELF, not part of the sealed container):

- The car-side command dispatcher (`CCmdClient::ap_monitor`) handles one
  show/hide pair for the second display. Command `0x2027` calls
  `ShowUI(display 1, "maps:/car/instrumentcluster")`; a companion command calls
  `StopUI(display 1)`. Both are the only callers of the show-UI wrapper.
- The URL is a fixed string. Nothing in this path carries a URL or view
  parameter from the car, and `lylinkapp` never requests the more specific
  `maps:/car/instrumentcluster/map` or `.../instructioncard` pages, which
  appear only as strings in `libwcarplay_new.so`.
- The phone's suggested UI pages are forwarded to the car side
  (`SuggestUI` -> `sendSuggestUI`), but nothing visible turns the car's answer
  into a different URL for display 1.

Working hypothesis (not proven): the adapter always asks the phone for the
generic cluster page, so the phone renders a default cluster view that mirrors
the main map rather than the independent map and instruction-card pages a
wired head unit would request.

### The head-unit info the car provides (captured from the adapter)

The adapter keeps the car's head-unit info and serves it back from `/tmp`:
`/tmp/lyHidDes.bin` is a 4-byte little-endian length followed by a binary property
list (`plistlib` reads it), `/tmp/iapinfo.bin` is a tag/length record of strings
(make, model, software version), and `/tmp/ly_alt_screen` is a single byte. They are
readable after a capture build (`scripts/hooks/capture.sh`), at
`http://<adapter>/dbg/<name>`. They contain car and Bluetooth identifiers: do not
commit them.

What the plist declares (one car, structure only):

- `displays`: a main display (type 110, touch input, 60 fps) and a second display
  (type 111, 1920x720, 60 fps, night mode on) with a single `viewAreas` entry (full
  panel plus a `safeArea`), `adjacentViewAreas` empty and `initialViewArea` 0.
- `altScreenSuggestUIURLs`: only `maps:/car/instrumentcluster`, the base page. So
  this car never asks for the `/map` or `/instructioncard` pages, which is why changing
  the page in `lylinkapp` could not help.
- A single 64-bit `features` bitmask (bits 7, 9, 18, 26, 32, 37, 38 set) and no
  `enabledFeatures` dictionary. `modes`, `audioFormats`/`audioLatencies`,
  `hidDevices`, `statusFlags` and the usual identity fields complete it.

### What the adapter's own log shows (one car session, 14 s to 30 s)

Captured with `scripts/hooks/capture.sh` (lylinkapp's log lines redirected
to stderr). The sequence, with stream sizes from the car's own head-unit info:

- The main screen stream starts first (1152x1182), then the alt display stream
  (1920x720, H.264, "altPlayer1") 170 ms later. So the phone does set up a second
  display and stream real video to it (about 8.6 MB in 16 s, 449 frames over 1 KB).
- When navigation starts the modes change to "turns controller", the car-side command
  0x2027 arrives and `lylinkapp` calls ShowUI for `maps:/car/instrumentcluster`. The
  phone also suggests that same page back (`_AirPlaySessionSuggestUI`).
- Completion callbacks (ShowUI, StopUI, SendiAPMessage) all report `status[-6705]`,
  including routine iAP messages, so that value is not informative on its own.

Not yet known: what the phone draws on that alt stream. `patch_capture_alt1.py`
records its key frames so they can be decoded and looked at.

### Info-file override

Before calling `SetInfoFile`, `lylinkapp` runs `access("/data/test.plist")`. If that
file exists it is used instead of `/tmp/lyHidDes.bin` ("set test plist" in the log).
This allows testing a modified head-unit description without touching the car.

### Experiments run

See [experiments.md](experiments.md). Summary: changing the cluster page to `/map`
removed the turn banner without fixing map independence or ETA cards; adding a
request for alt display 2 changed nothing visible. Neither explains the gap to a
wired connection.

## Not examined

- `lylink`, the obfuscated container, was deliberately left alone.
- The device's updater binary is not in the image, so its checks are unknown.
- Nothing was dumped from the adapter itself. All analysis is of the vendor's
  public release image.
