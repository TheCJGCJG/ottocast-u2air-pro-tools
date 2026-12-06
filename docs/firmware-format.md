# Firmware format and update protocol (model 2702)

## update.img

```
<32 hex chars: md5 of everything after the first newline>  update.swu\n
<cpio archive, newc CRC variant, magic "070702">
    sw-description   SWUpdate manifest (plain text, no signature or hash fields seen)
    customer         xz squashfs, 256 KiB blocks, ~4.5 MB, zero-padded to 4,669,440 bytes
    kernel           Android boot image (zImage, 12-byte ramdisk)
```

The leading MD5 is the only integrity check visible in the package itself. What
the on-device updater verifies beyond that was not inspected.

`sw-description` runs a three-step flow: reboot into recovery, write `kernel` to
`/dev/by-name/boot` and `customer` to `/dev/by-name/customer`, then switch the
boot environment back to normal. The recovery image is not rewritten by a normal
update, which is why a bad `customer` image should be recoverable.

## customer squashfs

- `app/` binaries and scripts: `lyLink.sh` (startup), `lyLoadModule.sh`,
  `led_test.sh`, `blink.sh`, `lylinkapp`, `libwcarplay_new.so`, `btapp`, ...
- `app/logo/` boot images: `800x480.png`, `1024x480.png`, `768x884.png` (the
  blue splash, three head-unit sizes) and `bg.png` (already black).
- `ota/www/` the adapter's web UI (HTML, JS, CGI binary).
- `dev/console` is a character device (5,1). `unsquashfs` as a normal user
  cannot create it, so the rebuild re-adds it with `mksquashfs -p`.
- `app/lylink` is a vendor-obfuscated container that the startup script unpacks
  into `/tmp/app` at boot. It was left alone.

## Upload protocol (what the web page does)

- `GET /cgi-bin/index.cgi?id=host` returns JSON: `sys.appver`, `update`, name,
  and the settings below.
- `POST /cgi-bin/index.cgi?id=upload`, multipart field `file`, takes the whole
  `update.img`. Returns `{"code": 0, "msg": "upload successful"}`.
- `update` state: `0` idle, `1`/`2` writing, `3` finished (power-cycle to boot
  the new image), `>3` failure. While updating, `appver` reads `00000000.…`.
- The vendor's page normally downloads the image in the browser from
  `https://cpbox-abroad.oss-us-west-1.aliyuncs.com/<model>/update.img` (manifest
  at `…/<model>/version.json`; the `.2` suffix of `appver` selects this
  overseas bucket) and posts it on. The adapter itself has no internet access.

## Settings exposed by the web UI

Set with `GET /cgi-bin/index.cgi?id=set&<key>=<value>`: `model` (resolution
preset), `func` (`carplay`/`hicar`), `icon`, `mic`, `vid`, `aud`, `delay`,
`gps`, `led`, `display` (adaptive mode), `hicar`, `wifi` (channel), `aa`, and
`rst=1` (factory reset). Which ones appear depends on the model code.
