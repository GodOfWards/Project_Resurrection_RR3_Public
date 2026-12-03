# Game data zips on devel's file site (contents, 2026-11-17)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

What is inside each GPU data zip at
<https://rr3-upload.example.org/asset_zips/>, the files the old manual
install used before the game downloaded its own data. Player guide:
[docs/manual-install.md](../docs/manual-install.md). GPU background:
[gpu-variants.md](gpu-variants.md), [asset-download.md](asset-download.md) §9.

## Method

Only each zip's central directory was read (the file list at the end of a
zip), with HTTP byte ranges: no zip was downloaded. A script read the
end-of-central-directory record (zip64 where present), then the central
directory, and counted the entries by path. Tom's A15 (Mali, normal zip)
gave the same picture from the phone side: `.depot/gui_assets` holds
`960x640` (and a few `480x320`), no `2048x1536`.

Notes on the server: the first request for a zip could take minutes
(Cloudflare, `cf-cache-status: BYPASS`); later ranges came fast.

## Result

| Zip | Zip size | Unpacked | Files | Menu art (`gui_assets`) | Textures | Root folder |
|---|---|---|---|---|---|---|
| `com.ea.games.r3_row_mali.zip` | 4.56 GiB | 7.26 GiB | 44,576 | 960x640: 5,962 | `.etc` 19,201 | `com.ea.games.r3_row_mali/` |
| `com.ea.games.r3_row_mali-alternate-001.zip` | 5.45 GiB | 8.17 GiB | 44,782 | 2048x1536: 6,335 | `.etc` 19,507 | `com.ea.games.r3_row_mali alternate/` |
| `com.ea.games.r3_row_adreno.zip` | 4.73 GiB | 7.43 GiB | 45,024 | 960x640: 5,963 | `.atc` 19,225 | `com.ea.games.r3_row_adreno/` |
| `com.ea.games.r3_row_adreno+alternate.zip` | 5.81 GiB | 8.53 GiB | 47,074 | 2048x1536: 6,707 | `.atc` 19,617 | `com.ea.games.r3_row_adreno alternate/` |
| `com.ea.games.r3_row_powervr-002.zip` | 6.25 GiB | 8.95 GiB | 44,820 | 960x640: 6,333 | `.ptc` 19,561 | `com.ea.games.r3_row_powervr/` |
| `com.ea.games.r3_row_powervr-alternate-001.zip` | 6.26 GiB | 8.95 GiB | 44,825 | 2048x1536: 6,336 | `.ptc` 19,561 | `com.ea.games.r3_row_powervr alternate/` |
| `com.ea.games.r3_row_powervr-alternate-NEW.zip` | 5.38 GiB | 8.06 GiB | 44,738 | 2048x1536: 6,335 | **`.etc` 19,507** | `files/` |
| `com.ea.games.r3_row_xclipse-002.zip` | 5.88 GiB | 8.59 GiB | 46,814 | 960x640: 6,685 | `.dxt` 19,597 | `com.ea.games.r3_row_xclipse/` |
| `com.ea.games.r3_row_xclipse-alternate-001.zip` | 5.88 GiB | 8.59 GiB | 46,819 | 2048x1536: 6,688 | `.dxt` 19,597 | `com.ea.games.r3_row_xclipse alternate/` |

Every zip also has 29–41 files of the other GUI size and 30–40 at
480x320 (a few event pictures), and 7–8 textures in other formats.

Layout of a zip (all but `-NEW`):

```
<root>/RR3 v14.0.1_row.apk            EA's original APK (100 MiB)
<root>/com.ea.games.r3_row/cache/     UnityAdsCache (2 MiB)
<root>/com.ea.games.r3_row/files/
    .depot/                           the game data (7.3–9.0 GiB)
    apk/                              1,553 files unpacked from the APK (34 MiB)
    doc/                              sample saves and settings (19–28 files, 10 MiB)
    mb/, .nomedia, notifications.dat
```

`-NEW` has only the `files/` part, at the zip's root, with `doc/` but no
APK and no `cache/`.

## What it means

- **Normal vs alternate is the menu art size.** Normal = **960x640** GUI
  set; alternate = **2048x1536** GUI set instead (not in addition). The
  car and track textures are the same format within a GPU. Tom's 1080p
  phones (A15, A32) run on normal. The game doesn't choose a set by
  device type: it uses the largest menu-art folder **on disk** that isn't
  bigger than the screen in both width and height (see "How the game
  picks the menu-art size" below). So which zip a phone has decides
  which art it uses; "tablets need alternate" was an assumption, not
  something the game requires.
- **`powervr-alternate-NEW` is not PowerVR data.** Its textures are
  Mali's `.etc`, and its counts match `mali-alternate-001` (6,335 GUI
  files, 19,507 `.etc`). It looks like the Mali alternate set repackaged as
  a bare `files/` folder. A PowerVR phone needs `powervr-002` or
  `powervr-alternate-001`. For devel: rename or remove it.
- **Every zip holds a `files/doc` with sample saves** (`character.2.dat`,
  `character.2.dat_vip_max_upgrades_no progress`, …, `TempSaveGame.dat`,
  `CC_Data`, some `friendsList.pld`). None holds `prr_secret.dat`.
  Extracting a whole zip over a player's `files` replaces their save and
  recreates `doc` (wrong folder group, [rish-guide](../docs/rish-guide.md)
  Part 2). A manual install skips `doc`.
- **Every zip but `-NEW` holds EA's original `RR3 v14.0.1_row.apk`.**
  It isn't ours: installing it would replace our build (other signature).
  A manual install skips it.
- Wrong GPU zip: the game keeps only its GPU's best texture format, and
  the shipped asset list marks every variant as present, so it may never
  fetch the missing format ([asset-download.md](asset-download.md); not
  tested in game).

## How the game picks the menu-art size (lib, 2026-11-18, #923)

Read in the develified lib (read-only). **seen** = read in the code; not
tested on a phone.

- **Screen size, once at start-up** (**seen**): `AssetDownloadService`
  init lambda `$_0` 0xbeea70 reads the platform's width and height
  (vfuncs +0x28 / +0x30) into two globals (GOT 0x1f6fdf0 / 0x1f6fdf8).
  If `ALLOW_RETINA` (string 0x3b8dc2, looked up by 0x13c65a8) is off, it
  stores **960x480** instead.
- **Download filter** 0xbec830 (**seen**): parses `/gui_assets/%dx%d/`
  (0x459d64) or `/images_%dx%d/` (0x426b40) in each list entry. It skips
  the entry **only when W > screen width and H > screen height**. With no
  screen size yet (< 1) nothing is skipped. For each asset it keeps the
  largest area (W×H).
- **GUI loader** 0x10f8cf8 (**seen**; logs `Res base: %dx%d` and
  `Res order:`): lists the `gui_assets/<W>x<H>` folders on disk (`%ux%u`,
  0x461d4b), with the screen size read live from the same vfuncs. It drops
  a folder when W > screen width and H > screen height. With
  `ALLOW_RETINA` off it also drops one with W ≥ 961 and H > 480. It
  computes each folder's aspect ratio and diagonal but only logs them
  (`(%f, %f) - %f - %s`). The order (sort 0x10f9948) is **height
  descending, then width**; the loader (0x10f9520) uses the first atlas
  that loads.
- `GetDeviceIsTablet` / `GetIsTablet` (0x3e34b6 / 0x481de3) are not on
  this path.

What it means:

- With `ALLOW_RETINA` on, 2048x1536 is dropped only on a screen under
  2048 wide **and** under 1536 high, in pixels as the platform reports
  them. A 2400x1080 phone, a tablet and a Galaxy Z Fold 7 all keep it:
  inner 2184x1968, cover 2520x1080, in either orientation. So folding a
  phone doesn't change the menu art (#923).
- With `ALLOW_RETINA` off, every screen counts as 960x480: 2048x1536 is
  dropped and 960x640 kept. **Where `ALLOW_RETINA` comes from**
  (tweakable, server setting or default) **and its value on our builds
  isn't known.**
- **Unknown:** whether the vfuncs return the full panel or a scaled
  render size.

## Not checked

- File contents (no zip was downloaded), only names and sizes.
- `PR-All-files-fix.rar` (May) and `pr_files_2.2.zip` (Jul) in the same
  folder, and the two iOS zips.
- Whether b57 downloads our update pack on top of a zip's data (expected:
  the zip's data is older than our asset updates).
