# Command templates (detailed)

What every line of the [command templates](../commands.md) does, what to
check after it, and what goes wrong. The commands themselves are the same
ones as in [installing-details.md](installing-details.md),
[getting-files-details.md](getting-files-details.md),
builds-details.md and
[crash-logs-details.md](crash-logs-details.md); the templates only collect
them in one place and replace the parts that change with variables.

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).
> Package name `com.ea.games.r3_row`.

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

## How the templates work

Each template that changes from one use to the next starts with a short
block that sets shell variables, for example:

```sh
VER=0.5.1-test1
BUILD=b12
```

Edit the values, paste that block, then paste the rest. The commands use
them as `$VER`, `$BUILD` and so on. Variables are kept until Termux is
closed; after that, set them again.

Assumed layout (from [getting-files-details.md](getting-files-details.md)
and [installing-details.md](installing-details.md)):

| Path in Termux | What |
|---|---|
| `~/storage/downloads/` | The phone's `Download` folder (after `termux-setup-storage`). Same folder as `/sdcard/Download/` inside `rish` |
| `~/storage/downloads/develified.apk` | The original APK the patched ones are built from |
| `~/rish`, `~/rish_shizuku.dex` | Shizuku's shell, run as `./rish` from `~` |
| `~/rr3/tools/`, `~/rr3/tables/` | This repo's tools and tables |
| `~/rr3-apk/` | Build folder for your own experiments, with your signing key `key.pk8` and `cert.pem` (devel builds don't need it) |

Rules that every template follows:

- **One `./rish` line at a time.** Lines pasted after a `rish` command can
  end up as its input and never run. Wait for the prompt to come back.
- **`rish` can't see Termux's home.** It runs as the Android `shell` user,
  which can read `/sdcard/...` and `Android/data`, but not
  `/data/data/com.termux/...`. Files pass through `/sdcard/Download/`.
- **Quotes in `rish` lines.** `"..."` lets Termux fill in variables like
  `$SAVE` before `rish` runs. `'...'` passes the text unchanged; templates
  use it where nothing needs filling in or where the `$` is meant for the
  `rish` side.
- **Game closed** (swiped away) before reading or writing the save, so it
  doesn't overwrite the file.
- **Root instead of Shizuku:** replace `./rish -c` with `su -c`.

## File names

From [builds.md](../builds.md): every library build has a number `bNN` and,
on the main line, a version.

| File | Name | Example |
|---|---|---|
| Library | `libRealRacing3-v<version>-bNN.so.gz` | `libRealRacing3-v0.5.1-test1-b12.so.gz` |
| Library without debug menu | `libRealRacing3-v<version>+nodebug-bNN.so.gz` | `libRealRacing3-v0.5.1-test1+nodebug-b11.so.gz` |
| Side experiment | `libRealRacing3-bNN-<name>.so.gz` | `libRealRacing3-b08-lts-all.so.gz` |
| Signed APK | `rr3-v<version>.apk` | `rr3-v0.5.1-test1.apk` |

For a `+nodebug` build, put the `+nodebug` in `VER`
(`VER=0.5.1-test1+nodebug`, `BUILD=b11`). For a side experiment, set `LIB`
and `APK` by hand instead of using the two lines that build them.

## 1. Build an APK from a patched library

| Line | What it does | Check |
|---|---|---|
| `LIB=...`, `APK=...` | Build the file names from `VER` and `BUILD` | |
| `mkdir -p ~/rr3-apk/lib/arm64-v8a && cd ~/rr3-apk` | The folder must be `lib/arm64-v8a/` so the library lands at that path inside the APK | |
| `gunzip -c ~/storage/downloads/$LIB > lib/arm64-v8a/libRealRacing3.so` | Unpacks the library; `-c` leaves the `.gz` in Download | `No such file`: the name in Download doesn't match `VER`/`BUILD` |
| `python3 ~/rr3/tools/rr3_build.py id lib/arm64-v8a/libRealRacing3.so` | Says which build the unpacked library is | Must show the version and build you set. `unknown` = wrong or damaged file, or `tables/builds.csv` in `~/rr3` is out of date |
| `cp ~/storage/downloads/develified.apk game.apk` | Fresh copy of the original APK every time, so nothing from an earlier build is left over | |
| `zip -d game.apk 'META-INF/MANIFEST.MF' 'META-INF/*.SF' …` | Removes only the signature files, which no longer match once the library changes. Keeps `META-INF/services/` (Kotlin coroutines), which the old `'META-INF/*'` also deleted (#223). `name not matched` for a pattern is harmless | |
| `zip -0 game.apk lib/arm64-v8a/libRealRacing3.so` | Replaces the library, stored uncompressed (`-0`) like the original | |
| `zipalign -p -f 4 game.apk aligned.apk` | Aligns the entries (`-p`: native libraries to memory pages) so Android can load the library straight from the APK | |
| `apksigner sign --key key.pk8 --cert cert.pem --out $APK aligned.apk` | Signs with your key; must come after `zipalign`. Our servers see the result as a different player from your devel builds | Error about the key: you're not in `~/rr3-apk` or the key is missing. Never make a new key unless you accept a full reinstall |
| `python3 ~/rr3/tools/rr3_build.py id $APK` | Reads the library back out of the signed APK | Same version and build as before |
| `cp $APK ~/storage/downloads/` | Puts the APK where the installer can open it | |

The first-time key creation is in
[installing-details.md](installing-details.md#1-build-the-patched-apk-termux);
it is left out of the template so a typo can't replace the key.

No `rr3_build.py`? `unzip -p $APK lib/arm64-v8a/libRealRacing3.so | md5sum`
and compare with the `lib_md5` column of
`tables/builds.csv`.

## 2. Install it

An APK signed with the same key as the installed game installs as an
**Update** and keeps all data. Back up the save first anyway (template 3).

Devel builds (public and test) are all signed with devel's key, so each
installs as an update over the last.

If Android says "App not installed" or "package conflict", the installed
game was signed with another key (the original `develified.apk`, your own
build, or someone else's). That needs the one-time back up, uninstall, install, restore
from [installing-details.md](installing-details.md#2-first-install-coming-from-the-original-develifiedapk),
using template 5 for the backup and restore. A `versionCode` lower than the
installed one is refused as a downgrade.

After installing, run template 6 to confirm the phone has the build you
meant.

## 3. Back up the save

| Line | What it does |
|---|---|
| `STAMP=$(date +%Y%m%d-%H%M)` | Date and time, like `20261013-1830`, so backups don't overwrite each other |
| `./rish -c "cp .../files/doc/character.2.dat /sdcard/Download/character.2.dat.$STAMP"` | Copies the save to Download. Double quotes so Termux fills in `$STAMP` |

Check the copy's size in a file manager: a save is about 4 MB. A 0-byte
copy or `Permission denied` means the `doc` folder lost its group (below):
run 4b, start the game so it writes the save once, close it, copy again.

## 4. Put a save in place

**4a.** `SAVE` is the file name in Download (for example an edited
`out.dat`, or a backup `character.2.dat.20261013-1830`). The `rish` line
overwrites the game's save with it. Back up the current one first
(template 3). If the game ignores the change, the file's checksum is wrong:
see [save-file-details.md](save-file-details.md).

**4b. Doc-folder fix.** `Android/data/com.ea.games.r3_row` belongs to the
game with group `1078` and the setgid bit, so new files inside it get group
`1078`, which the `shell` user (`rish`, file managers using it) can read.
When `files/doc` is deleted and created again by `rish` or ZArchiver, it
belongs to `shell` and loses the setgid bit. Files the game writes into it
afterwards get the game's private group (mode `660`), and `rish` can no
longer read them: 0-byte copies, `Permission denied`.

```sh
./rish -c 'chgrp 1078 /sdcard/Android/data/com.ea.games.r3_row/files/doc && chmod 2770 /sdcard/Android/data/com.ea.games.r3_row/files/doc'
```

`chgrp 1078` gives the folder its group back; `chmod 2770` sets setgid
(`2`) and full access for owner and group. Then let the game save once (open
it, play or change a setting, close it) so the save file is written again
with the right group. Confirmed on Tom's phone, 2026-10-12. Other folders
the game writes under `files/` may need the same after a restore; only
`files/doc` has been seen to fail so far. Full guide (setup, check, fix):
[rish-guide-details.md](rish-guide-details.md).

## 5. Back up and restore all game data

Needed before uninstalling (first install of an APK with a different key).

| Line | What it does |
|---|---|
| `cp -r .../com.ea.games.r3_row /sdcard/Download/rr3-backup` | Copies the whole data folder (game data and save) to `Download/rr3-backup`. Check there is enough free space |
| `rm -rf .../files && cp -r /sdcard/Download/rr3-backup/files .../com.ea.games.r3_row/` | After reinstalling and opening the game once: deletes the new empty `files` and copies the backup in |

The restore recreates `files/doc` as the `shell` user, which is exactly the
case 4b fixes, so run 4b straight after. With the full game data in a zip
instead of a backup, extract it into `Android/data/com.ea.games.r3_row/`
with ZArchiver and run 4b too.

## 6. Which build is installed?

```sh
python3 ~/rr3/tools/rr3_build.py id --installed
```

It runs `pm path com.ea.games.r3_row`, reads the library inside the
installed APK and looks its md5 up in `tables/builds.csv`. If plain Termux
can't run `pm`, do it in two steps (one line at a time):

```sh
./rish -c 'cp "$(pm path com.ea.games.r3_row | head -n1 | cut -d: -f2)" /sdcard/Download/rr3-installed.apk'
python3 ~/rr3/tools/rr3_build.py id ~/storage/downloads/rr3-installed.apk
```

Single quotes on purpose: `$(pm path ...)` has to run on the `rish` side.
More in builds-details.md.

## 7. Re-sign someone else's APK (test builds)

**Not for devel builds:** they install with template 2 as they are.
Re-signing one changes the phone's Android id for the game, so the server
sees a new player (no times, ghosts or username;
[installing-details.md](installing-details.md#who-signs-the-builds)).
Own experiments only.

`IN` is the APK in Download, `OUT` the name of the re-signed copy. Unlike
template 1, the whole APK is kept as it is (it can have its own code and
assets); only its signature is replaced with yours, so it installs as an
**Update** over your build.

| Line | What it does |
|---|---|
| `aapt dump badging test.apk \| head -1` | Must show `name='com.ea.games.r3_row'` and a `versionCode` at least the installed one. Another package name is a separate app and needs no re-signing |
| `zip -d test.apk 'META-INF/*.SF' ...` | Removes only the signature files. `name not matched` for a pattern is harmless |
| `zipalign`, `apksigner` | As in template 1 |

The test build has its own library, so our patches are not in it. Check it
with `rr3_build.py id ~/storage/downloads/$OUT` (expect `unknown` unless
it's a library we numbered). Full notes:
[installing-details.md](installing-details.md#4-re-sign-someone-elses-apk-test-builds).

## 8. Crash log

```sh
./rish -c 'logcat -b crash -d > /sdcard/Download/rr3-crash.txt'
```

`logcat -b crash -d` prints the crash buffer once and exits; the `>`
writes it on the `rish` side straight into Download. Works any time after
the crash until the phone reboots. The interactive way from
[crash-logs.md](../crash-logs.md) (`./rish`, then the `logcat` line, then
`exit`) gives the same file. How to read it:
[crash-logs-details.md](crash-logs-details.md).

## 9. Get the develified library

Takes `libRealRacing3.so` out of the original APK, with no Shizuku needed.
The md5 should be `0e8cc145c5a8b5d9e8ee9a4cb9483793` (develified); anything
else is a different APK. The patch tools don't check the md5, but they
refuse a library whose bytes at their patch places don't match, which a
different APK's almost always does. From the installed
game instead: [getting-files-details.md](getting-files-details.md#method-b-from-the-installed-game-shizuku-or-root).

---

Summary: [commands.md](../commands.md).
