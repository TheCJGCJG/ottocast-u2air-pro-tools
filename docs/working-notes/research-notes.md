# Research notes: independent cluster map / ETA cards (Polestar 2)

> **LLM working notes.** Written by Claude (an AI assistant) while it and I worked on this adapter, mostly as a log of what
> was tried and what was learned. It's here so the dead ends are on record. Nothing in it is checked beyond what it says it
> checked, some of it is guesswork or turned out wrong, and later pages in `docs/` supersede it. Start with the README.

Status: SOLVED on 2026-12-06, see [dual-display.md](../dual-display.md). These are the working notes behind it, in the
order they were written, including leads that turned out not to matter. The to-do lists below are historical.

## Lead found: prior art on the same platform
https://github.com/zakklmv/wireless-carplay-altscreen-dongles has working cluster zoom/View/turn-by-turn on
Liaoyuan (LY) adapters (Ottocast CA530 ly5140, ly7101 is ARMv7 like ours). Method: an `LD_PRELOAD` library
(`libLyH.so`, set in `lyLink.sh`) loaded into `rcpservice` and `lylinkapp`, patching in memory after a code-byte check:
- car `changeMapZoomLevel` forwarded to the phone (stock replies success and drops it)
- car `showUI` URL passed through instead of the hard-coded one
- phone told the cluster has `viewAreas`; `updateViewArea` logged/forwarded
- their tests were on a Skoda MHI2; not tried on a Polestar. Our model 2702 is not in their table.

## Finding: rcpservice is a plain file at runtime
`lyLink.sh` runs `lypack d lylink /tmp/app` and starts `/tmp/app/rcpservice` (musl armhf). So no key work is needed:
the decrypted binary sits in RAM. `EXPOSE_RCP=1` (hook flag) ships an `rcp_expose` marker; `lycapture.sh` then
symlinks `/tmp/app` to `/rcp/` on the adapter's web server (read-only, nothing written to flash). Built, not flashed:
`update-exposercp.img` (fps60 + capture + EXPOSE_RCP, sha 59030bcf...). Bench step (adapter powered at the desk, no car):
flash, then `curl http://adapter/rcp/rcpservice`. Keep the binary out of the repo. This unlocks items 1 to 3 as plain
static analysis and gives the offsets needed for a preload patch.

## Open questions at the time (historical)
1. Runtime patching of the sealed `rcpservice` (preload lib, armv7, built with clang plus the Tina libc). This is the
   way past the sealed blob. Flashing needs the owner's go.
2. Find out whether the Polestar sends `changeMapZoomLevel` / `showUI` / `updateViewArea` to the adapter. `rcpservice`
   drops them, so `lylinkapp` never logs them. Log them from a preload hook first (no behaviour change).
3. `rcpservice` reports `huInfo viewAreaCount = 0` and zero view-area origin/size to `lylinkapp` (b3.ly.log ~l.712,
   787-790; logcat 672) even though the car's /info has one 1920x720 view area with a safe area. The phone-facing
   `displays` plist does carry it. Check where the zeros come from and whether the phone gets `viewAreas` enabled
   (`supportsViewAreas:0` in every run, including PATCH_VIEWAREAS runs).
4. The adapter synthesizes `displayPanels` (uid `Cluster_Display`, zIndex 1) although the car sends none. Compare
   with a wired session (phone logging profile + sysdiagnose, one wired and one adapter run).
5. The car's iAP2 identification has no RouteGuidanceDisplay component and no 0x52xx messages, so ETA cards
   are not iAP2-native on this car. Do not chase this.
6. The adapter sends the car a fake iPhone8.1 / iOS 19A404 identity (in sealed `rcpservice`). Check whether the car gates
   features on it.
7. Dual-cluster patch broke the car session; cause unproven.

## More prior art (read 2026-12-05)
Repos: kamgurgul/mib2q-carplay, luka-dev/mib2q-carplay-rgi (docs/altscreen-and-video/ALTSCREEN_CLUSTER_VIDEO.md),
shihabal3amri/DiPlay (docs/VIEW_AREAS.md), rizzocorp1/mib3-moi3-altscreen, jonny190/mh2p-cluster PR 23,
yuedizhibo/MHI2Q-CarPlay-AltScreen. All describe the head-unit side; none is Polestar.
Claims worth testing (their decompile-derived claims, not verified by us):
- A. The cluster display entry carries `properties` = ["Instrument Cluster", "showsInstruments"]. `showsInstruments`
  gives displayLocation 0 (cluster rather than centre console), and Maps then renders its own complementary view
  instead of mirroring. Our phone-facing `displays` and `displayPanels` (b3.ly.log ~1440-1540) have NO `properties` key,
  and the car's own /info has none either. Check whether the earlier displayPanels plist override included it; if not,
  add `properties` to display 111 and to the panel, via the test-plist route (no code patch needed).
- B. Cluster uuid must differ from display 0 and `displayPanels` needs non-empty `initialVideoStreams` (ours does).
- C. `viewAreas` safe-area width under ~498 px makes iOS hide the third-party turn card and ETA. Ours is 720 wide
  (safeArea 600,160 720x404), above it.
- D. URL flags: `maps:/car/instrumentcluster?showETA=..&showSpeedLimit=..&showCompass=..`, `/map` drops the card,
  `maneuverLayout=topAligned|left|right`. Ours already gets showETA=yes from the phone.
- E. Commands from the car side: showUI {uuid,url}, forceKeyFrame, setNightMode, changeMapZoomLevel {uuid,zoomDirection},
  updateViewArea {uuid,viewAreaIndex,animationDurationMillis,adjacentViewAreas}; updateViewArea without
  adjacentViewAreas is acked but ignored. The phone owns zoom and takes relative steps.
- F. `enabledFeatures` in the control SETUP response must contain altScreen (ours does); the hook must not claim hevc.
- G. Liaoyuan adapters in zakklmv's table need their rcpservice patched for zoom/showUI pass-through; ly7101 is ARMv7.
Top candidate: A, a pure data change. The /info we send the phone is built in libwcarplay from the car's reply plus
the synthesized displayPanels (`_getDisplayPanels`, `Cluster_Display`).

## Theory A status
The earlier displayPanels override (panels.json) had no `properties` key, so A was never tested. Built, not flashed:
`update-props.img` (sha 5c31d9f6...): fps60 + capture + EXPOSE_RCP + test plist with `properties` =
["Instrument Cluster","showsInstruments"] on display 111 and on the Cluster_Display panel. Note: the hook splits
TEST_PLIST_SET on spaces, so write a space inside a JSON string as  .
Car check: does the cluster map now scale independently of the main map, and do cards appear? Revert = update-fps60.img.

## Finding: the car's showUI URL is discarded (likely cause of missing ETA cards)  [static analysis, 2026-12-05]
rcpservice (readable at /rcp/ on the EXPOSE_RCP image; unpacked by `lypack d` to /tmp/app) logs the car's showUI:
`ShouUI url:maps:/car/instrumentcluster?showCompass=user&showETA=yes&showSpeedLimit=no` and forwards it to lylinkapp
as command 0x2027 with payload "<uuid>|<url>\0" (rcpservice 0x1c020; show calls at 0x2de4c). lylinkapp's 0x2027
handler (0x22a34-0x22a5c) reads the payload, ignores it, and asks the phone for the fixed page
`maps:/car/instrumentcluster` (no flags). Others (mib2q-carplay docs) say the flags decide ETA / compass / speed limit,
so the phone never hears showETA=yes. Earlier cluster-map.img changed the fixed page, which is why that did nothing useful.
Patch: scripts/patch_showui_passthrough.py (hook flag PATCH_SHOWUI_URL=1) passes the car's URL when the payload is
well formed, else the fixed one. Cave lives in the extended first segment (0x32d5c); 12 payload cases emulated with
unicorn (scripts/analysis/test_showui_cave.py, needs `pip install unicorn`). Built, not flashed:
`update-showui.img` (sha 529273212596be92...) and `update-showui-props.img` (+ theory A properties, sha 8d0a59198af620f2...).
The first test to run is update-showui.img alone. Check in /dbg/b<N>.ly.log for the ShowUI the phone then receives.
Also noted: car-side commands librcarplay handles = forceKeyFrame, stopUI, updateViewArea, showUI, requestUI, requestSiri,
setNightMode, duckAudio. There is no changeMapZoomLevel handler; no "not supported now" line appeared in any captured log.
`huInfo viewAreaCount=0` in rcpservice is a log of GetHUInfo's own struct only; the phone still gets the view area.

## GPS pass-through  [static analysis + web search, 2026-12-06]
- Web UI "GPS" (Default / Mode 1) is saved as gps=0/1 in /mnt/UDISK/cf.db and read by rcpservice at boot (`get gps config =N`,
  so a change needs a power cycle). Default (0): rcpservice creates /tmp/ly_no_hugps; libiap_new then announces NO location
  component to the phone and filters LocationInformation / Start / Stop (log: "msg:... is disabled by /tmp/ly_no_hugps").
  The phone uses only its own GNSS and the adapter plays no part. Mode 1 (1): the adapter announces its own location
  component, named "ly-location", hard-coded to sentence types 17 (GPGGA fix data), 18 (GPRMC) and 20 (vehicle speed), and relays the
  phone's StartLocationInformation to the car and the car's LocationInformation NMEA (0xFFFB) back. NOTE: an earlier
  statement here that Mode 1 offers GPRMC only was wrong; it offers all three.
- The car's own ident (iapinfo.bin) offers the same three types (ids 0x11, 0x12, 0x14), so Polestar 2 loses nothing in Mode 1.
  A head unit offering fewer types would still be advertised as providing all three (untested risk).
- Differences vs wired: extra hop and re-wrapping (car -> adapter -> phone); fixed announcement; Default sends no car fix or
  speed at all (no dead reckoning help in tunnels). Not verified: whether update rate / every message is relayed unchanged,
  and whether the relay can stall on long runs (no timer or limit seen in libiap_new).
- Reported "GPS freezes after 30-40 min" on this adapter and a friend's aftermarket BMW unit. Setting was probably Default
  (b3 log: gps config 0), so the adapter was not involved. The owner's theory: phone on a wireless charger, got hot, throttled.
  Plan: try Mode 1 on a long drive (car receiver then covers a throttled phone); note phone temperature warning / charging.
  If the freeze persists on Mode 1, build logging that counts FFFB messages per minute.
- Online: no report matching exactly. Related: head-unit GPS corrupted by OBD polling (Alpine thread), phone prefers the
  head unit's GPS without judging it, iOS 18 position jumps, Ottocast advertises "GPS Passthrough Mode". Maps location set to
  "Always" + Precise Location are commonly suggested. No source ties GPS sleep to heat; treat as a theory.
- Polestar 2 GNSS part not confirmed. Expect a multi-constellation receiver with dead reckoning from vehicle speed; the car
  only sends GGA/RMC/speed (no gyro/accelerometer sentences).

## Video quality  [2026-12-06]
- No bitrate negotiation: the phone encodes H.264 (main stream seen as High profile level 4.2) at the display size and
  maxFPS from the display list (main 1152x1182@60, cluster 1920x720@60 with PATCH_ALT_FPS); the adapter relays NAL units
  untouched (lyx264 only draws the idle splash/BT-name screen, 768x884, not the video). SETUP latencyMs is 25.
- Levers: HEVC (the car enables it, the adapter tells the phone "HEVC supported: N", supportsHEVC:0; setup code is in
  libwcarplay_new.so) and mainBuffered (car enables it, phone told off). Unknown whether the relay path or the car decode HEVC.
  Real bitrate not measured: add timestamped frame-size logging to measure.

## Zoom, HEVC, audio  [static analysis of rcpservice/librcarplay/libwcarplay/lylinkapp, 2026-12-06]
- Zoom: AirPlay command `changeMapZoomLevel {uuid, zoomDirection}` (0 = in, non-zero = out per other projects' docs; one command = one
  relative step; the phone owns the zoom level). libwcarplay_new.so contains AirPlayReceiverSessionChangeMapZoomLevel but nothing
  references it, lylinkapp has no zoom string, librcarplay (car side) has no zoom handler. Car commands librcarplay handles:
  forceKeyFrame, stopUI, updateViewArea, showUI, requestUI, requestSiri, setNightMode, duckAudio. A zoom command would be dropped.
  No "HU send command ... not supported" line in any captured log, so the Polestar may never send one.
- HEVC: phone-facing libwcarplay can recognise an H.265 stream and prints "HEVC supported: N" (config supports.enabledFeatures.hevc,
  hevcInfo unhandled). The car-facing path (rcpservice + librcarplay) only has H.264/AVCC code (ScreenPlayerSendAVCC, avcc head,
  getCarplaySPS); no hvcC/H.265 handling found. The car's /info has no hevcInfo. So flipping the phone-facing flag would hand HEVC
  frames to H.264-only code; mirroring the car's capability is not enough. Needs a car-side sender change (preload) or repack.
- Audio: phone link is lossy AAC (adapter advertises media = AAC-LC 48k stereo; calls/Siri/nav prompts = AAC-ELD 16k/24k mono and
  48k); libwcarplay decodes with FDK to PCM; lylinkapp resamples with swr only when rates differ (force music rate 48000);
  PCM goes to rcpservice over local sockets (main 48k/2ch, alt 48k/1ch, siri 24k/1, phone 16k/1) and on to the car as raw PCM
  (car advertises media PCM 48k/16/stereo 0x8000, alert 48k mono 0x4000, phone/speech PCM 16k/24k mono). Only the mic/call
  uplink is re-encoded (AAC-ELD, FDK encoder in libwcarplay). Media = one lossy generation (the phone's AAC-LC; bitrate set by
  the phone, not logged). This car advertises PCM-only for media, so wired CarPlay would carry lossless PCM: the wireless
  path is lossy by the adapter's choice. Idea: advertise PCM 48k stereo for media to the phone (formats table in
  libwcarplay initConfigFromInfoFile; PCM entries exist); unknown whether iOS sends PCM over Wi-Fi.
- Audio mode (aud=0..3, flash): in lylinkapp only mode 1 is compared (focus handling in ReceiveModesChanged); rcpservice also
  reads it (settings struct field +0x10 at 0x23e24); its consumers are not traced yet.
- Research (web, third-party sources, 2026-12-06): wired CarPlay carries uncompressed LPCM; wireless CarPlay uses AAC-LC for media
  (Apple's spec as relayed by adapter reviews and forum posts); speech uses AAC-ELD or Opus. So the PCM-over-Wi-Fi idea above
  probably will not work (iOS is expected to refuse or ignore it); treat wireless AAC-LC as the ceiling. Not confirmed from Apple
  documentation. HEVC was tried later: see ../hevc.md.

## Car test 2026-12-06: update-showui.img did nothing (bug found)
- Log b6: rcpservice logged the car's full URL (showETA=yes), but lylinkapp still passed the plain page; no ETA, single map.
- Cause: rcpservice's sender (0x1c020) copies "<uuid>|<url>\0" but sends length len(uuid)+1+len(url), one short of the NUL.
  The first cave required a trailing NUL, so it always fell back to the fixed URL.
- Fix: the cave writes the NUL itself at buf[len] (the 0x2027 buffer at sp+628 takes 428 bytes in another handler).
  test_showui_cave.py now has the real-sender case. New image update-showui2.img (sha256 f7317d82...), not flashed yet.
- Also seen in b6: ShowUI completed with status -6705 even for the stock URL, so the phone may be rejecting it. Check after the next run.

## RESULT 2026-12-06: dual display works (update-showui2-props.img, sha256 04479f29...)
- update-showui2.img (showUI pass-through, NUL fix): ETA cards appear on the cluster; map still a copy of the main one.
- update-showui2-props.img (same + test.plist `properties` ["Instrument Cluster","showsInstruments"] on display 111 and the
  Cluster_Display panel): the owner confirmed ETA cards and an independent cluster map in the car, so theory A holds.
- Needed both parts: the car's URL (showETA=yes) reaching the phone, and the display declaring itself an instrument cluster.
- The build is now `scripts/build_dual_display.sh` (see ../dual-display.md). The `properties` the plist override adds are described there.
