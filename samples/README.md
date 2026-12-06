# Samples

## polestar2-high-performance-audio-lyHidDes.bin (+ .txt)

Head-unit info captured from: **Polestar 2 Long Range Dual Motor Performance, with Bowers and Wilkins audio, 2026, UK.**

The head unit reports its model as `Polestar PS2 High_Performance_Plus_audio`. The Bluetooth MAC and the session
GUID are zeroed and the two display UUIDs are replaced by placeholders (see `scripts/redact_hu_info.py`); everything else is as
the car sent it. Nobody has tried a build from the placeholder UUIDs, so if it misbehaves, capture your own file. Use it as the input to
`scripts/build_dual_display.sh` if your car matches, or capture your own (docs/dual-display.md). Tested in that one car only.
