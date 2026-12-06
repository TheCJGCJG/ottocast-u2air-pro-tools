# Independent cluster map and ETA cards

Tested: Polestar 2, one iPhone at a time, Ottocast U2-AIR Pro model 2702, firmware `26102316.2702.2`.
Result: the instrument cluster gets its own map scale and the ETA / instruction cards, as with a wired
connection. Other cars may differ; other firmware is refused by the patch checks.

## Why the stock adapter doesn't do it

Two separate things were missing.

1. **The car's cluster page request never reached the phone.** The car asks for
   `maps:/car/instrumentcluster?showCompass=user&showETA=yes&showSpeedLimit=no`. The adapter's car-side
   service (`rcpservice`) forwards it to `lylinkapp` as command `0x2027` with the payload `<display uuid>|<url>`.
   `lylinkapp` read the payload and then always asked the phone for the fixed page `maps:/car/instrumentcluster`,
   so `showETA=yes` was lost. Fix: `patch_showui_passthrough.py`.
   - The sender's length field is one byte short of the NUL it copies, so the patch writes the NUL itself.
     (The first version required a NUL and silently did nothing; found from a car log.)
2. **The phone treated the cluster as a copy of the main display.** The car's display description declares no
   `properties` for the cluster display. Declaring `["Instrument Cluster", "showsInstruments"]` on it (and on a
   matching `displayPanels` entry) makes Maps render its own cluster view. Fix: a `test.plist` override
   (`make_test_plist.py --cluster-properties`) that `lylinkapp` reads in place of the car's file.

Both were needed: URL only gave ETA cards with a copied map.

## Build it

You need the stock image (`scripts/fetch_firmware.sh 2702 work`) and **your own car's display description**,
`lyHidDes.bin`. It holds your car's identifiers, so it isn't in this repo and you shouldn't publish it.

Getting `lyHidDes.bin`:
1. Build and flash any image whose hook is `capture.sh` (for example
   `scripts/build_patched.sh work/stock/update-26102316.img work/capture.img work/c scripts/hooks/capture.sh`).
   It copies the car's data files to the adapter's flash and serves them at `http://<adapter>/dbg/`.
2. Connect it to your car once and start CarPlay.
3. Join the adapter's Wi-Fi and download `http://192.168.1.101/dbg/lyHidDes.bin`.

**Same car as the sample?** `samples/polestar2-high-performance-audio-lyHidDes.bin` (readable dump next to it) is a
redacted capture from a Polestar 2 Long Range Dual Motor Performance with Bowers and Wilkins audio (2026, UK; see `samples/README.md`). The Bluetooth MAC (`deviceID`,
`bluetoothIDs`), the `pi` GUID and the two display UUIDs are replaced with zeros and placeholders
(`scripts/redact_hu_info.py` does that for your own file if you want to share one). The UUIDs were the same in every session
I saw. I don't know whether your car matches displays by them, so the redacted sample is untested: a build from it may need
your own capture instead. If your car differs (other model year, trim
or audio package), capture your own as above and compare. The sample is untested by anyone else.

Then:

```sh
scripts/build_dual_display.sh work/stock/update-26102316.img work/dual.img lyHidDes.bin
scripts/flash.sh work/dual.img      # asks first; update=3 means done; then unplug and replug the adapter
```

The image also sets the cluster display to 60 fps (`patch_alt_fps.py`) and blanks the boot splash. It has no logging or
capture tooling; for a debug build use `scripts/hooks/capture.sh` instead (it keeps logs on the adapter, served at
`http://192.168.1.101/dbg/`, so you can look for `ShowCarPlayUI` with `showETA=yes` after a drive). Recovery from
anything: flash the stock image again.

## Tests

`scripts/analysis/test_showui_cave.py` runs the pass-through cave in an emulator (`pip install -r requirements.txt`) against a
copy of the patched `lylinkapp` named `lylinkapp.showui` in the current directory, with the real sender's payload layout
and edge cases. The patches check every byte they rely on and refuse to run on any other build.

## Not solved / ideas

- The car never sends a map zoom command and the adapter has no handler for one; the scale button is inside Maps.
- HEVC video: the phone side works, but this car declines it ([hevc.md](hevc.md)). Lossless audio over wireless CarPlay doesn't exist: it is AAC-LC (see `working-notes/research-notes.md`).
