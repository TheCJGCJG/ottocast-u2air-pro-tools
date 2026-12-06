# What the GPS, audio and video settings actually do

Written from reading the adapter's code (model 2702, firmware `26102316.2702.2`) and a few weeks of testing in one car, a
Polestar 2. Where something is a guess or came from a third-party source, it says so. The adapter's web UI is at
`http://192.168.1.101` once you're on its Wi-Fi.

## GPS: "Default" or "Mode 1"

The setting is stored as `gps=0` or `gps=1` and read when the adapter boots, so changing it needs a power cycle.

**Default.** The adapter tells the phone that the car has no location source and drops any location messages in either
direction (the log says `... is disabled by /tmp/ly_no_hugps`). The phone navigates on its own GPS. The car's receiver is never
used, even though the car has one.

**Mode 1.** The adapter tells the phone the car has a location source, named `ly-location`, and passes the car's GPS data
across. It offers three kinds of data: GGA (position fix), RMC (position, speed, course) and vehicle speed. The phone then
decides for itself whether to use them. The Polestar offers the same three, so nothing is lost in this mode.

Why you might care:
- A car's receiver usually has dead reckoning from the wheel speed, so it keeps a position in tunnels and car parks where a
  phone loses it. Default gives you none of that. Mode 1 should.
- It adds a hop: car, adapter, phone. I didn't verify that every message is relayed unchanged or at the car's update rate, or
  that the relay can't stall on a long drive. The code has no timer or limit I could find.
- If the adapter claims all three data types and your car only supplies two, it will still announce three. Untested.

Reports of the location freezing after 30 to 40 minutes: I suspected the phone getting hot on a wireless charger, not the
adapter, since that setup was on Default and the adapter wasn't involved. That is a theory. I found no source linking GPS
sleep to heat. If it matters to you, try Mode 1 on a long drive: the car's receiver then covers a throttled phone.

## Audio

**The codec.** Wireless CarPlay audio is lossy. The adapter advertises the media stream to the phone as AAC-LC, 48 kHz stereo.
Calls, Siri and navigation prompts use AAC-ELD (16 or 24 kHz mono, and 48 kHz). The adapter decodes whatever the phone sends to
plain PCM, resamples only if the rates differ, and hands that PCM to the car. So there is exactly one lossy step on the media
path, the phone's AAC-LC encode, and its bitrate is picked by the phone. The adapter only re-encodes the microphone for calls
(AAC-ELD).

**Why not lossless?** Wired CarPlay carries uncompressed PCM, and this car advertises PCM for media, so it could take lossless.
The wireless link is the limit. Third-party write-ups (adapter reviews and forum posts, not Apple documentation) say wireless
CarPlay uses AAC-LC for media, so telling the phone "I take PCM" is expected to be ignored or refused. I did not try it. Treat
AAC-LC as the ceiling for any wireless adapter.

**The "Audio mode" setting (0 to 3).** It is not a codec choice. Only Mode 1 changes behaviour that I could find in the code:
it alters how the adapter handles audio focus when the car and phone both want the speakers (in `lylinkapp`'s
`ReceiveModesChanged`). If you get media stopping or ducking at the wrong moments, try Mode 1. The other values are stored but
I couldn't find anything that reads them, though the car-side service also loads the setting and I didn't trace everything
that uses it.

## Video quality

The adapter doesn't negotiate bitrate. The phone encodes H.264 (High profile, level 4.2 for the main stream) at the size and
frame rate the car's display list declares, and the adapter passes the frames through untouched. The only picture the adapter
draws itself is the idle screen before CarPlay starts. So the quality knobs are the display size, the frame rate (the cluster
fps patch changes what the phone is told) and the codec. HEVC would help in theory; see [hevc.md](hevc.md) for why it doesn't on
this car. I haven't measured the real bitrate.

## Zoom

There's no button for it in the adapter. The only CarPlay command for map zoom is `changeMapZoomLevel`, one relative step per
command, and the phone owns the zoom level. The adapter's phone side has code for it that nothing calls, and the car side has
no handler. The Polestar never sent one in any log I captured, so the scale button is inside Maps.
