# Manual install of the game data (detailed)

Every step of [manual-install.md](../manual-install.md), with why it's
needed and what can go wrong. What each zip contains, with counts:
[analysis/asset-zips.md](../../analysis/asset-zips.md).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

## 0. Status

| What | Status |
|---|---|
| Zip contents (normal = 960x640 menu art, alternate = 2048x1536; `doc` and EA's APK in every zip; `-NEW` is Mali data) | Read from the zips' file lists, 2026-11-17 (no zip downloaded) |
| Normal Mali zip on 1080p phones | Works: Tom's A15 and A32 |
| Part 2A (Termux `unzip` + `rish cp`) and Part 2B (`tar` + `adb push`) as written | Untested |
| b57 downloads our update pack on top of a zip's data | Expected, untested |
| Which screens use the alternate (2048x1536) art | Read in the lib (2026-11-18, #923): the game uses the largest menu-art folder on disk that isn't bigger than the screen in both width and height, so any phone with 2048x1536 on disk uses it ([asset-zips.md](../../analysis/asset-zips.md), "How the game picks the menu-art size"). Unknown: the value of `ALLOW_RETINA` (off = 960x640 only). Not tested on a phone |
| GPU by chip table | General knowledge, not checked phone by phone |

## 1. When to use it

Our APK (b46 and later) downloads the game data from our server by itself,
for every GPU. A manual install is the fallback when that download never
finishes (slow or blocked connection, a server problem), or for a phone
that will be offline. It was how everyone installed before the download
worked with our APK.

## 2. Which zip

- **GPU:** the data differs only in the texture format: Mali `.etc`,
  Adreno `.atc`, PowerVR `.ptc`, Xclipse `.dxt`. The game keeps the
  format its GPU reports as best ([asset-download.md](../../analysis/asset-download.md)
  §9). With another GPU's zip the textures it wants are missing, and the
  game's asset list says they are present, so it may never fetch them
  (not tested in game).
- **Checking the GPU on the phone:** `dumpsys SurfaceFlinger` prints a
  `GLES:` line with the GPU's vendor and name (for example `ARM, Mali-G57`
  or `Qualcomm, Adreno (TM) 619`). It needs `rish` or `adb` (shell
  rights). Untested on every phone; the chip table in the summary is the
  fallback. Apps like CPU-Z show the GPU too.
- **Normal or alternate:** see [asset-zips.md](../../analysis/asset-zips.md).
  Normal = menu art at 960x640, alternate = at 2048x1536, otherwise the
  same. There is no tablet check: the game uses the largest menu-art set
  on disk that fits the screen (status table above), so either zip works
  on any screen. A 1080p phone with the normal zip uses 960x640 (Tom's A15
  and A32).
- **Don't use** `com.ea.games.r3_row_powervr-alternate-NEW.zip` (Mali
  textures in a PowerVR name, no root folder), `PR-All-files-fix.rar` or
  `pr_files_2.2.zip` (older packs, not checked), or the iOS zips.

## 3. Space

| Zip | Download | Unpacked |
|---|---|---|
| Mali normal / alternate | 4.6 / 5.5 GB | 7.3 / 8.2 GB |
| Adreno normal / alternate | 4.7 / 5.8 GB | 7.4 / 8.5 GB |
| PowerVR normal / alternate | 6.3 / 6.3 GB | 9.0 / 9.0 GB |
| Xclipse normal / alternate | 5.9 / 5.9 GB | 8.6 / 8.6 GB |

(GiB, from the file lists.) The Termux way holds the zip and the unpacked
copy in `Download`, then a second copy in `Android/data`: deleting the
zip after unpacking keeps the peak near twice the unpacked size. The PC
way needs the zip and unpacked copy on the PC, and the `Download` copy
plus the final copy on the phone.

## 4. What is skipped, and why

| Part of the zip | Why it's skipped |
|---|---|
| `files/doc/` | Sample saves (`character.2.dat` and variants, `TempSaveGame.dat`, `CC_Data`). They would replace the player's save. No zip has `prr_secret.dat`, but replacing the folder recreates `doc` without its shared group, so later save copies come out empty ([rish-guide-details.md](rish-guide-details.md) section 1) |
| `RR3 v14.0.1_row.apk` | EA's original APK. Another signature: it can't update ours, and installing it instead would lose our builds' features and our server |
| `com.ea.games.r3_row/cache/` | Unity Ads cache, not game data |

Kept: `files/.depot` (the data), `files/apk` (files the game unpacks from
its APK; it would make them again anyway), `files/mb`, `.nomedia`,
`notifications.dat`.

## 5. Copying into `Android/data`

- **Into the existing `files` folder:** the game's folders carry group
  `1078` and the setgid bit, so files copied in by `shell` stay readable
  for the game and for later backups. `cp -r src/. dst/` merges into the
  existing folder instead of replacing it.
- **Through `Download` from a PC:** `adb push` straight into
  `Android/data` failed with `remote fchown() failed` on a Galaxy A15
  (2026-11-08, [splash-logo.md](../splash-logo.md)); pushing to `Download`
  and copying with `adb shell cp` worked.
- **Termux `unzip`:** Info-ZIP `unzip` 6.0 reads zip64 (zips over 4 GB).
  The `'*/com.ea.games.r3_row/files/*'` pattern matches every zip but
  `-NEW` (whose root is `files/`); `-x '*/files/doc/*'` skips the sample
  saves. The root folder name differs per zip (`… alternate` has a space),
  so the `rish cp` uses `*`.
- **Windows `tar`:** Windows 10 (1803+) and 11 include `tar.exe`
  (libarchive), which reads zip files and supports `--exclude`. Whether it
  handles these zip64 files is untested. Fallback: `Expand-Archive`
  (unpacks everything), then delete `…\files\doc` and the `.apk` by hand
  before pushing.

## 6. After the copy

- The zips date from July and October 2026. Our server serves newer data
  (update pack, music, OMP car groups), which b57 downloads at the next
  online start. Expected, untested on top of a zip.
- Login: untouched, because `files/doc` was skipped. On a fresh install
  (no backup) the game makes a new player at its first online start.

## Troubleshooting

| What you see | Cause | Do this |
|---|---|---|
| `unzip: … not found` | `unzip` not installed | `pkg install unzip` (`NO_PUBKEY` error: `apt install termux-keyring` first, [getting-files.md](../getting-files.md)) |
| `caution: filename not matched` | Zip without the usual root (`-NEW`, old packs) | Use a zip from the summary's table |
| `No space left on device` | Not enough free space | Section 3; delete the zip after unpacking |
| `tar: Error opening archive` | `tar.exe` can't read the zip | Section 5 fallback (`Expand-Archive`) |
| `cp: … Permission denied` | Shizuku not running, or wrong path | Start Shizuku; check `./rish -c id` |
| Missing textures | Wrong GPU zip | Section 2 |
| Missing menu pictures | Wrong set for the screen | The other set (normal ↔ alternate) |
| Save replaced / `CCDI0` | A zip's `doc` was copied | Restore the `files/doc` backup ([adb-guide.md](../adb-guide.md) Part 5 or the Termux site page, Part 5) |

---

Summary: [manual-install.md](../manual-install.md). Every detailed doc is
in [`details/`](.).
