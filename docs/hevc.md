# HEVC (H.265) video

**Experimental and unproven.** It works as far as the phone and the adapter go. The one car I tried it in (a Polestar 2)
declines HEVC, so nobody has seen it produce a picture. It's here so you can try it on a car that might accept it.
Firmware `26102316.2702.2` only. Leave it off unless you're testing.

The adapter never offers HEVC to the phone: the `hevc` flag in `libwcarplay_new.so` stays 0, because the config table has no
`supports.enabledFeatures.hevc` key. Phones will use it if asked, and a higher-efficiency codec should give a better picture
at the same bitrate (not measured).

## Build and use

```sh
PATCH_HEVC=1 scripts/build_dual_display.sh work/stock/update-26102316.img work/hevc.img lyHidDes.bin
# or any build_patched.sh image with the hook scripts/hooks/release.sh and PATCH_HEVC=1 in the environment
```

After flashing, the web UI at `http://192.168.1.101` has an "HEVC video" row under GPS. It asks for confirmation before
switching on, and the car-side part takes effect after a power cycle. Off is the default. If CarPlay shows a green or
blank screen, switch it off (join the adapter's Wi-Fi from a phone) or reflash the stock image.

## What the patches do

1. `patch_hevc_feature.py` (phone side, `libwcarplay_new.so`): when `/tmp/ly_hevc` exists, the HEVC flag byte is set, so the
   `enabledFeatures` list sent to the phone includes `hevc` and the `hevcInfo` property is answered. It also stops the library
   cutting the 94-byte `hvc1` sample-entry header off the codec packet. A receiver tells HEVC from H.264 by `hvc1` at bytes
   4..8 of that packet (as in the AirPlay mirroring protocol), and without it the car decodes `hvcC` as `avcC`. Emulator test:
   `scripts/analysis/test_hevc_cave.py`.
2. `patch_rcp_hevc.py` (car side): the adapter's car-facing service acts as the iPhone and sends the car a fixed feature list
   with no `hevc` in it. This adds it. `rcpservice` and `librcarplay.so` are sealed in flash and unpacked into RAM at boot, so
   `payload/lyrcpatch.sh` patches the RAM copy before the service starts, and only if the bytes are the expected ones.
   Emulator test: `scripts/analysis/test_rcp_hevc_cave.py`.
3. `patch_webui_hevc.py`, `payload/hevc.cgi`, `payload/lyhevc.sh`: the switch. It's stored as
   `/mnt/UDISK/ly_wifi_list_hevc`, because the updater's cleanup script deletes everything in that partition except names like
   `ly_wifi_list*`, `bt*` and a few others. `lyhevc.sh` recreates `/tmp/ly_hevc` from it at boot.

## What happened in the car

| Test | Result |
| --- | --- |
| Phone offered HEVC, car-facing side unchanged | Green flash. The phone sent HEVC, but the codec packet reached the car as bare `hvcC`. |
| Same, with the `hvc1` header kept | Green screen, no error in the log, normal-sized frames, no keyframe requests. |
| Boot patch meant to add `hevc` to the car's feature list | Never ran. The adapter has no `od`, which the script used for its byte check, so it refused to patch. |
| Boot patch fixed (uses `cmp`) | `hevc` is in the request to the car. The car's reply still lists only `viewAreas` and `altScreen`. HEVC video then gives a green screen. |

So this car's CarPlay app is H.264 only, whatever its decoder hardware can do. The first four tests were run before the `od`
fix, so only the last one says anything about the car.

## Untested

- Any other car, or any other firmware.
- Whether a car that does list `hevc` in its reply would accept the codec packet as built here (the 234-byte `hvc1` atom).
- Picture quality or bitrate against H.264.
