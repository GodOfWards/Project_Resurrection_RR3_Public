# Manual install of the game data (summary)

For when the game's own download doesn't work: put the game data for your
phone's GPU into `Android/data` by hand, from a data zip, while keeping
your save and login key. Normally you don't need this: our APK downloads
its data by itself. Coming from EA's Play Store game with its data
already downloaded: [migrate.md](migrate.md) keeps that data. Detailed version (why, what's in the zips, more
failures): [details/manual-install-details.md](details/manual-install-details.md)
(every detailed doc is in [`details/`](details/)). For the PRR site at
`/manual-install` (source: [website/manual-install.markdown](website/manual-install.markdown)).
What's in each zip: [analysis/asset-zips.md](../analysis/asset-zips.md).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

**Status:** written 2026-11-17 from the zips' file lists; the steps as a
whole are untested.

**You need:**
- Our APK installed and opened once ([installing.md](installing.md); the
  link is on <https://site.example.org/update>).
- One way into `Android/data`: Shizuku and Termux on the phone
  ([termux-guide.md](termux-guide.md)), or a Windows PC with ADB
  ([adb-guide.md](adb-guide.md)).
- **Free space:** on the phone about **20 GB** (Termux way) or **10 GB**
  (PC way, plus about 15 GB on the PC). A zip is 4.6–6.3 GB and unpacks
  to 7.3–9 GB.

**Never do these:**
- Don't extract a whole zip over the game's `files`: every zip has a
  `files/doc` folder with someone else's save, which would replace yours.
- Don't install the `RR3 v14.0.1_row.apk` inside the zips: it's EA's
  original, not ours.
- Don't use `com.ea.games.r3_row_powervr-alternate-NEW.zip`: despite its
  name it holds Mali data.

## Part 1. Pick the zip

1. **Your GPU.** Look up your phone's chip, or ask the phone (Termux:
   `./rish -c 'dumpsys SurfaceFlinger | grep GLES'`; PC: `adb shell
   "dumpsys SurfaceFlinger | grep GLES"`). The line names the GPU.

   | Chip | GPU | Zip |
   |---|---|---|
   | Qualcomm Snapdragon | Adreno | `com.ea.games.r3_row_adreno.zip` |
   | Most MediaTek (Dimensity, Helio G/P), Google Tensor, older Samsung Exynos, Kirin | Mali | `com.ea.games.r3_row_mali.zip` |
   | Samsung Exynos 2200, 2400, 1580 and newer | Xclipse | `com.ea.games.r3_row_xclipse-002.zip` |
   | Some older MediaTek (Helio A22, P22, G35, G37) | PowerVR | `com.ea.games.r3_row_powervr-002.zip` |

2. **Normal or alternate.** Either works on any phone or tablet. They
   differ only in the menu pictures: **normal** has 960x640 ones,
   **alternate** has bigger 2048x1536 ones, for sharper menus on large or
   high-resolution screens (`…mali-alternate-001`, `…adreno+alternate`,
   `…powervr-alternate-001`, `…xclipse-alternate-001`). The game uses the
   biggest set that fits your screen. Not sure: take normal.
3. Download it from <https://rr3-upload.example.org/asset_zips/>.

## Part 2A. On the phone (Termux + Shizuku)

Termux and `rish` set up ([termux-guide.md](termux-guide.md)); the zip in
`Download`. One line at a time; change `ZIP` to your zip's name.

1. Install `unzip` (once):
   ```sh
   pkg install unzip
   ```
2. **Back up your `files/doc`** (<https://site.example.org/termux>,
   Part 5), and close the game.
3. Unpack only the game data (no `doc`, no APK):
   ```sh
   unzip -q ~/storage/downloads/ZIP '*/com.ea.games.r3_row/files/*' -x '*/files/doc/*' -d ~/storage/downloads/rr3-data
   ```
   Takes several minutes. To save space, delete the zip afterwards.
4. Copy it into the game's existing `files` folder:
   ```sh
   ./rish -c 'cp -r /sdcard/Download/rr3-data/*/com.ea.games.r3_row/files/. /sdcard/Android/data/com.ea.games.r3_row/files/'
   ```
   No output means done (it takes a while).
5. Remove the unpacked copy:
   ```sh
   rm -r ~/storage/downloads/rr3-data
   ```
6. Go to Part 3.

## Part 2B. From a Windows PC (ADB)

`C:\RR3` and ADB set up, phone connected ([adb-guide.md](adb-guide.md));
the zip downloaded into `C:\RR3\data`. PowerShell, one line at a time,
all in the same window; change `ZIP` to your zip's name.

1. **Back up your `files/doc`** ([adb-guide.md](adb-guide.md) Part 4); this
   also closes the game.
2. Unpack only the game data (no `doc`, no APK, no cache):
   ```powershell
   tar -xf C:\RR3\data\ZIP -C C:\RR3\data --exclude "*/files/doc/*" --exclude "*.apk" --exclude "*/cache/*"
   ```
3. Find the unpacked `files` folder:
   ```powershell
   $f = (Resolve-Path "C:\RR3\data\*\com.ea.games.r3_row\files").Path
   ```
4. Copy it to the phone's `Download` (takes a while):
   ```powershell
   adb push $f /sdcard/Download/rr3-files
   ```
5. Copy it into the game's existing `files` folder, then remove the copy:
   ```powershell
   adb shell 'cp -r /sdcard/Download/rr3-files/. /sdcard/Android/data/com.ea.games.r3_row/files/'
   ```
   ```powershell
   adb shell rm -r /sdcard/Download/rr3-files
   ```
6. Go to Part 3.

## Part 3. Check and start

1. Your save and login key are untouched: `files/doc` still has your
   `character.2.dat` and `prr_secret.dat`
   (Termux: `./rish -c 'ls -l /sdcard/Android/data/com.ea.games.r3_row/files/doc'`).
2. Open the game **online**. It downloads our newer data on top (update
   pack, music, online car groups); let it finish.
3. Settings shows `[PRR b62-stable]` (or newer) and a Player ID (not
   `CCDI0`).

## When it doesn't work

| What you see | Do this |
|---|---|
| Out of space while unpacking or copying | Free space (see "You need"); delete the zip after unpacking |
| `unzip`: `caution: filename not matched` | The zip has another layout (`-NEW`, or an old pack): use a zip from the table |
| Cars, tracks or other textures missing | Wrong GPU zip: redo with the right one (Part 1) |
| Menu pictures missing | Try the other set (normal ↔ alternate) of the same GPU; untested whether this happens at all |
| Your save is gone | A zip's `doc` replaced it: restore your backup (Part 2A/2B step 1) |
| `CCDI0` afterwards | Your login key changed: restore `files/doc`; see [Known issues](known-issues-players.md) |
| `remote fchown() failed` | Copy through `Download` as in Part 2B, not straight into `Android/data` |
| Save copies 0 bytes afterwards | The doc-folder fix ([rish-guide.md](rish-guide.md#part-2-save-copies-are-0-bytes--permission-denied)) |

---

Detailed version: [details/manual-install-details.md](details/manual-install-details.md).
Every detailed doc is in [`details/`](details/).
