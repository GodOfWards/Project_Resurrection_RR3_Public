# Custom liveries (summary)

Replace a car's paint texture with your own PNG. No APK or save change, only
a game data file. Confirmed in game (BMW M4 GT3, 2026-10-12). Detailed version:
[details/liveries-details.md](details/liveries-details.md) (every detailed doc is in [`details/`](details/)).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU). Tested with the Mali game data, whose textures are
`.etc.dds.z`; other GPUs' game data use other texture files (untested).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Steps

1. Termux needs: `pkg install python-numpy python-pillow`. If it fails
   with `NO_PUBKEY` / "repository is not signed", run
   `apt install termux-keyring` first, then retry.
2. Copy the car's livery off the phone (game closed); keep the original:
   `files/.depot/vehicles/<car>/livery/<car>_ext*.etc.dds.z` under
   `Android/data/com.ea.games.r3_row/`. Example:
   `files/.depot/vehicles/2021_bmw_m4_gt3/livery/2021_bmw_m4_gt3_ext.etc.dds.z`.
3. Turn it into a PNG to paint on:
   ```sh
   python3 tools/rr3_livery.py extract 2021_bmw_m4_gt3_ext.etc.dds.z template.png
   ```
4. Edit `template.png` (same size, 1024x1024). It is the car's UV layout, so
   paint over the existing parts; transparency is ignored.
5. Turn your PNG back into a game file (the original supplies the header):
   ```sh
   python3 tools/rr3_livery.py import 2021_bmw_m4_gt3_ext.etc.dds.z mine.png 2021_bmw_m4_gt3_ext.etc.dds.z.new
   ```
   Converting takes about 10 seconds on a PC.
6. Rename the `.new` file to the original name, put it back in the same
   folder, start the game.

To undo, put the original file back.

## Why not the Tankonline texture tool

[Real-Racing-3-Texture-Extraction-Tool](https://github.com/Tankonline/Real-Racing-3-Texture-Extraction-Tool)
(Windows only) repacks PNGs as ETC2 and writes the `.z` file without the
4-byte size header. The game needs that header, and it does not load ETC2
DDS files. Details in [details/liveries-details.md](details/liveries-details.md).

---

Detailed version: [details/liveries-details.md](details/liveries-details.md). Every detailed doc is in
[`details/`](details/).
