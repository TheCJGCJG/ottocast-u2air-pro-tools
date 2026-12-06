# ottocast-u2air-pro-tools

Scripts and notes for changing the firmware of an Ottocast U2-AIR Pro wireless CarPlay adapter (model code `2702`,
Allwinner V851s, Tina Linux). It started as a way to get rid of the bright blue boot screen. It now also gets a car's
instrument cluster its own map and ETA cards.

I tested all of it on one adapter in one car: a Polestar 2, firmware `26102316.2702.2`. The patches check every byte they
touch and refuse to run on any other build, so on other firmware they stop rather than guess.

> **Use at your own risk.** Flashing modified firmware can brick the adapter and will probably void the warranty. Keep the
> stock image so you can upload it again. This is an independent hobby project, not affiliated with or supported by Ottocast
> or the adapter's manufacturer. No firmware is stored here; the scripts download it from the vendor's public update URL.

## What it can do

| Change | Status | Notes |
| --- | --- | --- |
| Black boot screens | works | `build_patched.sh` with no hook |
| Cluster map and ETA cards | works in a Polestar 2 | needs your own car's `lyHidDes.bin`: [docs/dual-display.md](docs/dual-display.md) |
| Cluster at 60 fps | works | part of the same build |
| HEVC video | **unproven** | the phone side works, the one car I tried declines it: [docs/hevc.md](docs/hevc.md) |

[docs/audio-gps-video.md](docs/audio-gps-video.md) explains what the adapter's own GPS, audio and video settings do. It also
says why lossless audio isn't possible over wireless CarPlay.

## You will need

- macOS or Linux with `python3`, `curl`, `bsdtar`, `mksquashfs` and `unsquashfs` (`brew install squashfs`).
- `pip install -r requirements.txt` only if you want to run the emulator tests or the analysis scripts.
- The adapter's Wi-Fi password. Connect your phone to the adapter's Wi-Fi, then look at that network in the phone's Wi-Fi settings and choose to show the password. The scripts never join networks or store passwords.

## Build and flash

Black boot screens only:

```sh
scripts/fetch_firmware.sh 2702 work
scripts/build_patched.sh work/stock/update-26102316.img work/black.img work
```

The cluster build (needs your car's display description first, see [docs/dual-display.md](docs/dual-display.md)):

```sh
scripts/build_dual_display.sh work/stock/update-26102316.img work/dual.img lyHidDes.bin
```

Then flash:

1. Join the adapter's Wi-Fi (the name looks like `OTTO-1234`). Its web page is at `http://192.168.1.101`, with no login.
2. `scripts/flash.sh work/dual.img` asks for confirmation, uploads, and prints progress.
3. Wait for `update=3` (about 80 seconds), then unplug the adapter and plug it back in. Your computer drops off the adapter's
   Wi-Fi while it reboots. Rejoin it and run `scripts/inspect_adapter.sh` to check the version.

Recovery from anything: upload the stock image the same way.

Builds are byte-for-byte reproducible. `build_patched.sh` prints a diff against the stock tree, so you can see exactly which files
changed.

## How the patching works

`build_patched.sh` unpacks the update image, runs an optional hook (an executable that edits the extracted tree), rebuilds the
squashfs with the stock settings, and replaces only the `customer` entry in the update package, fixing the checksums.
The hooks in `scripts/hooks/`:

- `release.sh`: the fixes and nothing else. This is the one to leave in the car.
- `capture.sh`: a debug build. It also saves the car's data files and the app logs to the adapter's flash and serves them at
  `http://192.168.1.101/dbg/`. You need it once to get your car's `lyHidDes.bin`. The logs hold your car's identifiers, so keep
  them to yourself.

Binary patches are small Python scripts in `scripts/` that check the bytes they replace. The ones that add code have an
emulator test in `scripts/analysis/`.

## Scripts

| Script | What it does |
| --- | --- |
| `fetch_firmware.sh` | Downloads the public release image for a model code and records its SHA-256 |
| `unpack.sh` | Splits an update image into its parts and extracts the `customer` squashfs |
| `build_patched.sh` | Unpacks, runs a hook, repacks and verifies |
| `build_dual_display.sh` | Builds the cluster map and ETA image from the stock image and your `lyHidDes.bin` |
| `build_variants.sh` | Rebuilds the experiment images listed in [docs/working-notes/experiments.md](docs/working-notes/experiments.md) |
| `flash.sh` | Uploads an image over the adapter's Wi-Fi and watches progress |
| `inspect_adapter.sh` | Read-only status and web UI dump (serial number and MACs redacted) |
| `repack_swu.py` | Replaces the `customer` entry in an update image and fixes the cpio CRC and MD5 header |
| `make_black_pngs.py` | Writes solid black palette PNGs of the right sizes |
| `make_test_plist.py` | Makes the head-unit info override; `--cluster-properties` declares the cluster display |
| `redact_hu_info.py` | Makes a shareable copy of a captured `lyHidDes.bin` (MAC and session GUID zeroed) |
| `patch_*.py` | Byte-checked patches of `lylinkapp` and `libwcarplay_new.so` |
| `diff_elf.py` | Shows which bytes differ between two files |
| `analysis/` | ARM string cross-reference, disassembly, free-space finder and the emulator tests |

## More

- [docs/dual-display.md](docs/dual-display.md): the cluster map and ETA fix, and how to do it for your car
- [docs/audio-gps-video.md](docs/audio-gps-video.md): what the settings do
- [docs/hevc.md](docs/hevc.md): HEVC, and why it doesn't work on the car I tried
- [docs/working-notes/findings.md](docs/working-notes/findings.md), [docs/firmware-format.md](docs/firmware-format.md): how the adapter and its update format work
- [docs/working-notes/experiments.md](docs/working-notes/experiments.md), [docs/working-notes/research-notes.md](docs/working-notes/research-notes.md): everything I tried, including what failed

MIT licence, see [LICENSE](LICENSE).
