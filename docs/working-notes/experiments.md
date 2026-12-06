# Experiments

> **LLM working notes.** Written by Claude (an AI assistant) while it and I worked on this adapter, mostly as a log of what
> was tried and what was learned. It's here so the dead ends are on record. Nothing in it is checked beyond what it says it
> checked, some of it is guesswork or turned out wrong, and later pages in `docs/` supersede it. Start with the README.

Everything here targets firmware `26102316.2702.2`. All images are built from the
vendor's stock image by `scripts/build_variants.sh` and are byte-reproducible.
Always keep the stock image; recovery from any of these is re-uploading it (or
the previous variant) with `scripts/flash.sh`.

| Variant | What changes | Result |
| --- | --- | --- |
| `black-splash.img` | Three boot splash PNGs replaced with black | Works: boot screen is black |
| `cluster-map.img` | Black splash, and the page `lylinkapp` requests for the cluster display changed to `maps:/car/instrumentcluster/map` | Negative: cluster lost the turn banner, map scale still not independent, no ETA cards |
| `second-display.img` | Black splash, plus an extra show/hide request for alt display 2 (`.../instructioncard`) | Negative: banner back (display 1 is stock), but no ETA cards and no independent map |

```sh
scripts/fetch_firmware.sh 2702 work
scripts/build_variants.sh work/stock/update-26102316.img out work
```

## Why a second display request

`lylinkapp` handles the car-side cluster command (`0x2027`) with a single call that
shows the generic cluster page on display index 1, and a companion command that
hides it. `libwcarplay_new.so`'s `ShowUI` accepts indices 0 to 2 and has state for
alt display 2, but nothing ever uses index 2. The hypothesis is that a car with
separate map and instruction-card displays never gets the second one. It is
unproven: the car's actual requests were not observed.

## How the patches are made

Both patches edit `app/lylinkapp`, a plain 32-bit ARM ELF, in place, and keep the
file size unchanged. Each script checks the exact bytes it expects first and
refuses to run on any other build.

- `patch_cluster_url.py` writes a longer URL into unreferenced zero padding in
  the read-only segment and rewrites the one PC-relative literal that pointed at the
  old string.
- `patch_second_display.py` writes the new URL plus a small A32 code cave into the
  same padding, and redirects the two `b 0x227a8` instructions that end the show
  and hide handlers (`0x22a5c`, `0x22d28`) to the cave. The cave repeats the
  original call for index 2 and branches back. Only r0 to r3 are touched.

The main segment loads at `0x10000` with file offset 0, so file offset = va - 0x10000.

## Redoing the analysis

Tools in `scripts/analysis/` (run with plain `python3`, not `-I`, because they
import a sibling module; they need `objdump` with ARM support):

```sh
# unpack the stock image first: scripts/unpack.sh <update.img> work
ELF=work/unpacked/customer-fs/app/lylinkapp

# what code references a string? (found the cluster handler this way)
python3 scripts/analysis/xref_strings.py $ELF "maps:/car/instrumentcluster"

# read the code around a reference
python3 scripts/analysis/disasm_range.py $ELF 0x22a44 0x22a5c

# find padding to hold a patch (check the first zero is not a string terminator,
# and ignore runs in .hash/.dynsym: those are real tables)
python3 scripts/analysis/find_free_space.py $ELF 40

# after building a patch: exactly which bytes changed?
python3 scripts/diff_elf.py $ELF <patched lylinkapp>
```

Typical loop: find the interesting strings with `strings`, locate the code with
`xref_strings.py`, read it with `disasm_range.py`, write a patch script with strict
pre-checks, add a hook in `scripts/hooks/`, build with `build_patched.sh`, then
verify with `diff_elf.py` and by disassembling the result. Hooks receive the
extracted customer tree and may edit anything in it.

## Flashing and the car test

Join the adapter's Wi-Fi, run `scripts/flash.sh <img>`, wait for `update=3`, then
unplug and replug the adapter. After the reboot the Mac drops off the adapter's
network; rejoin and confirm the version with `scripts/inspect_adapter.sh`.
In the car, check the cluster display against a wired connection: map scale
independent of the main map, turn banner, ETA cards.

## Result

`cluster-map.img` (tested in one car): the cluster still connected, kept the same
map scale as the main screen, still showed no ETA cards, and lost the turn banner
that the generic page had shown. So the page choice changes what the cluster
displays but is not what controls map independence or the missing cards.

`second-display.img` (same car): display 1 behaves as stock, so the turn banner is
back, but nothing new appears: no ETA / instruction cards and the map is still not
independent. Either the car has no second display slot, the phone ignores a request
for a display that was never set up, or the cards are not shown on a second display
at all. Not determined.

Conclusion: the page requested and the number of alt displays requested from
`lylinkapp` are not what separates this adapter from a wired connection. What the
car announces and how the sealed container relays it are the unexplored parts. For
a clean device, flash `black-splash.img`.

## Later experiments (polestar2-dual-display-fixes branch)

All built with `scripts/build_patched.sh` and a hook from `scripts/hooks/`; flags are environment variables read by
`capture.sh`. Tested in one car (Polestar 2), one phone at a time.

| Image / flag | What changes | Result |
| --- | --- | --- |
| capture / log images | Persist car data files and the app log to the adapter's flash, served at `/dbg/` | Works. Per-boot logs (`b<N>.*`, last three boots) from `update-rcplog` onward |
| `PATCH_VIEWAREAS` | libwcarplay always offers the `viewAreas` feature to the phone | No change on the cluster |
| `PATCH_ALT_URLS` | Offer only `maps:/car/instrumentcluster` to the phone | No change. Moot: I had misread the phone's own capability list as the adapter's |
| displayPanels test plist (`make_test_plist.py`) | Override the `displayPanels` property the phone reads | The override reaches the phone; no change on the cluster |
| debug shell (a CGI that ran shell commands as root; no longer in the repo) | Useful at the desk. Phone and Mac both on the adapter's Wi-Fi: CarPlay did not work with two clients | Removed: anyone on the adapter's Wi-Fi could use it |
| `PATCH_DUAL_CLUSTER` | Enable a second cluster stream (config + show/hide for display 2) | **Broke the car session**: no CarPlay session began. Cause unproven (the car boot's log was lost). Do not reuse as is |
| `PATCH_SHOWUI_URL` | Pass the car's cluster page URL (with `showETA=yes`) through to the phone | Works: ETA cards appear. First build did nothing (sender's length excludes the NUL); fixed |
| `PATCH_CLUSTER_PROPERTIES` (with `TEST_PLIST_SRC`) | Declare the cluster display as an instrument cluster via the head-unit info override | Works together with `PATCH_SHOWUI_URL`: independent cluster map and ETA cards. See [dual-display.md](../dual-display.md) |
| `PATCH_ALT_FPS` | Cluster display reported to the phone as 60 fps instead of 30 | Works: config reads `maxFPS` 60 and the cluster looked smoother in the car (owner's report; frame rate not measured in the logs). Kept; also on `main` |

## What the logs established

- Two stacks. The sealed `rcpservice` is a fake iPhone *sender* toward the car: its SETUP claims model `iPhone8.1`,
  iOS build 19A404, sourceVersion 566.25.21 and offers five features; the car enables only `viewAreas` and `altScreen`.
  `lylinkapp` + `libwcarplay_new.so` is the receiver the real phone talks to. The claim is constant whatever the real phone is.
- The car's `/info` reply (saved as `lyHidDes.bin`, a binary plist after a 4-byte header): main display type 110
  (1152x1182), cluster display type 111 (1920x720, one view area with a safe area), a single
  `altScreenSuggestUIURLs` entry `maps:/car/instrumentcluster`, no `displayPanels`, no initial URL.
- The adapter always suggests `maps:/car/instrumentcluster`; the phone answers with that page plus
  `showCompass=user&showETA=yes&showSpeedLimit=no`.
- The map scale / overview button is inside Maps on the main display (a touch), not a car control. The car never sends
  a scale or view-area command: the only car-to-adapter commands seen are 1010, 1000, 300a, 3003, 3005.
- `lylinkapp`'s frame-send function takes a message type (0 codec, 1 frame, 2 clock, 3 keep-alive), not a stream id:
  the link to the car side carries one cluster video channel.
- `lylinkapp` hard-codes the cluster stream at 1920x720, 293x110 mm, 30 fps (now patchable) and zeroes the second.

## Open ideas

- The car may tailor its `/info` to the phone identity it is shown. A wired capture would test it: the phone's own logs
  (CarPlay logging profile, then a sysdiagnose after a wired session and after an adapter session) can be diffed.
- Changing the claimed identity needs the sealed `rcpservice`, which is not reachable from the plain files.
