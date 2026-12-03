# Getting the game files: library, game data, save (detailed)

Everything in this repo starts from files that are on your phone: the game
library `libRealRacing3.so` (for library patches), the `.nct` game data
(for the event and car tables) and your save `character.2.dat` (for save
edits). This guide shows how to get each one, and how to put files back,
using Termux with **Shizuku** (no root) or Termux with **root**. Summary:
[getting-files.md](../getting-files.md).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU). Package name `com.ea.games.r3_row`.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## 0. What you need and why

| File | Where it is | Needed for | Needs Shizuku or root? |
|---|---|---|---|
| `libRealRacing3.so` | Inside the APK, at `lib/arm64-v8a/libRealRacing3.so` | Library patches ([patched-library.md](../patched-library.md)) | No, if you still have the APK file. Yes, to take it from the installed game |
| `.nct` game data | `Android/data/com.ea.games.r3_row/files/...`, or the `files` zip | Rebuilding the `tables/` files ([game-data.md](../game-data.md)) | Yes on Android 11+ (or use the `files` zip) |
| `character.2.dat` | `Android/data/com.ea.games.r3_row/files/doc/` | Save edits ([save-file.md](../save-file.md)) | Yes on Android 11+ |

Android 11 and later stop normal apps, including Termux, from reading
`Android/data`. Shizuku gives Termux a shell with ADB-level ("shell" user)
rights, which can read and write `Android/data` and read installed APKs.
Root can do all of that and more.

## 1. Set up Termux (once)

1. Install Termux. The F-Droid / GitHub build is recommended. On the Play
   Store build, first point it at a working package mirror:
   ```sh
   echo "deb https://packages-cf.termux.dev/apt/termux-main stable main" > $PREFIX/etc/apt/sources.list
   pkg update
   ```
   If `pkg` then fails with `NO_PUBKEY 5A897D96E57CF20C` / "repository is
   not signed" for packages-cf, the mirror uses a newer signing key than
   your Termux has. Update the keyring, then retry the install:
   ```sh
   apt install termux-keyring
   ```
   (Seen 2026-10-12; if that fails too, run `termux-change-repo` and pick
   another mirror.)
2. Install the tools used in these docs:
   ```sh
   pkg install python unzip zip openssl-tool apksigner aapt
   ```
   (`zipalign` comes with `aapt`; `md5sum` is built in.)
3. Give Termux access to shared storage, so `~/storage/downloads` is your
   `Download` folder:
   ```sh
   termux-setup-storage
   ```
   Accept the permission prompt.
4. Put this repo's `tools/` and `tables/` folders in Termux, e.g. in
   `~/rr3`, and run every `python3 tools/...` command from there.

## 2a. Shizuku setup (no root)

1. Install Shizuku and start it. On Android 11+ use **Wireless debugging**
   (Shizuku app → "Start via Wireless debugging", pair once with the code
   from Developer options). This has to be redone after every reboot.
   Alternatively start it from a computer with `adb`.
2. In the Shizuku app: **Use Shizuku in terminal apps** → **Export files**,
   and pick a folder, e.g. `Download/shizuku`. This writes `rish` and
   `rish_shizuku.dex`.
3. Copy them into Termux's home (shared storage can't run programs):
   ```sh
   cp ~/storage/downloads/shizuku/rish ~/storage/downloads/shizuku/rish_shizuku.dex ~/
   cd ~
   sed -i 's/PKG/com.termux/' rish        # tell rish it runs inside Termux
   chmod 700 rish
   chmod 400 rish_shizuku.dex             # Android 14+ refuses a writable .dex
   ```
4. Test it:
   ```sh
   ./rish -c id
   ```
   Expected: `uid=2000(shell) ...`. If it says Shizuku isn't running, start
   it again (step 1); if it asks for permission, allow Termux in the Shizuku
   app.

**Important:** commands run through `rish` act as the `shell` user, which
**cannot** see Termux's own home folder (`/data/data/com.termux/...`). Always
pass files between the two through shared storage, e.g.
`/sdcard/Download/`.

## 2b. Root setup

With a rooted phone (Magisk, KernelSU, ...), run the same commands through
`su -c '...'` instead of `./rish -c '...'`. Grant Termux root in the root
manager the first time. Root can also read Termux's home, but these docs
still use `/sdcard/Download/` so the steps are identical for both.

In the rest of this guide, `SH` means `./rish -c` (Shizuku) or `su -c`
(root). Write it out in full when you type the commands.

## 3. Get `libRealRacing3.so`

### Method A: from the APK file (no Shizuku or root)

If you still have `develified.apk` (e.g. in `Download`):

```sh
cd ~
unzip -p ~/storage/downloads/develified.apk lib/arm64-v8a/libRealRacing3.so > develified-libRealRacing3.so
md5sum develified-libRealRacing3.so
```

No Termux at all: ZArchiver (or any zip app) can open the APK as a zip;
extract `lib/arm64-v8a/libRealRacing3.so`.

### Method B: from the installed game (Shizuku or root)

1. Find where Android keeps the installed APK:
   ```sh
   ./rish -c 'pm path com.ea.games.r3_row'
   ```
   Output looks like
   `package:/data/app/~~XXXX==/com.ea.games.r3_row-YYYY==/base.apk`.
   If several lines come back (a split install), the library is in the one
   named `split_config.arm64_v8a.apk`.
2. Copy that APK to `Download` (replace the path with yours, without
   `package:`):
   ```sh
   ./rish -c 'cp /data/app/~~XXXX==/com.ea.games.r3_row-YYYY==/base.apk /sdcard/Download/rr3-installed.apk'
   ```
3. Take the library out, as in method A:
   ```sh
   unzip -p ~/storage/downloads/rr3-installed.apk lib/arm64-v8a/libRealRacing3.so > develified-libRealRacing3.so
   md5sum develified-libRealRacing3.so
   ```
   If the installed game is one of our patched builds, this file is that
   build, not the develified lib: the md5 tells ("Check which library you
   have" below). Use method A
   then, or `python3 tools/rr3_build.py id develified-libRealRacing3.so`.

One-liner version (Shizuku; use `su -c` for root):

```sh
./rish -c 'cp "$(pm path com.ea.games.r3_row | head -n1 | cut -d: -f2)" /sdcard/Download/rr3-installed.apk'
```

Root only, alternative: if the game was installed with its libraries
extracted, the file also exists as
`/data/app/~~XXXX==/com.ea.games.r3_row-YYYY==/lib/arm64/libRealRacing3.so`
and can be copied directly:
`su -c 'cp /data/app/*/com.ea.games.r3_row-*/lib/arm64/libRealRacing3.so /sdcard/Download/'`.
If that folder doesn't exist, use method B.

The rest of the docs call this develified copy `develified-libRealRacing3.so`. Keep it
unchanged: every patch starts from it.

### Check which library you have

| md5 | What it is |
|---|---|
| `0e8cc145c5a8b5d9e8ee9a4cb9483793` | `develified.apk` library. Every patch here applies |
| one in `tables/builds.csv` | One of our patched builds (b01 onwards); `python3 tools/rr3_build.py id FILE` names it |
| anything else | Not a build in our table: a newer or another APK (the GPU doesn't change it), or a patch nobody numbered. The tools don't check the md5; each refuses the library if the bytes where it patches don't match. Please report the md5 (see [`analysis/gpu-variants.md`](../../analysis/gpu-variants.md)) |

The tools check this themselves too:

```sh
python3 tools/rr3_tt_laps.py check develified-libRealRacing3.so   # "develified (1 lap)" on the develified library
```

Next: patch it ([patched-library.md](../patched-library.md)), then build and
install the APK ([installing-details.md](installing-details.md)).

## 4. Get the game data (`.nct` files)

Easiest: the `files` zip you installed the game data from contains them;
open it with ZArchiver or `unzip`.

From the phone (Shizuku or root):

```sh
./rish -c 'find /sdcard/Android/data/com.ea.games.r3_row/files -name "events.dat.nct" -o -name "cardesc.list.nct"'
./rish -c 'cp /sdcard/Android/data/com.ea.games.r3_row/files/<path from above>/events.dat.nct /sdcard/Download/'
./rish -c 'cp /sdcard/Android/data/com.ea.games.r3_row/files/<path from above>/cardesc.list.nct /sdcard/Download/'
cp ~/storage/downloads/events.dat.nct ~/storage/downloads/cardesc.list.nct ~/rr3/
```

They live under `files/.depot` or `files/apk` (`data/events.dat.nct`,
`vehicles/data/cardesc.list.nct`). Then see [game-data.md](../game-data.md).

## 5. Get and put back the save

Close the game completely first (swipe it away), so it doesn't overwrite
the file.

Copy out (and keep this original safe):

```sh
./rish -c 'cp /sdcard/Android/data/com.ea.games.r3_row/files/doc/character.2.dat /sdcard/Download/character.2.dat'
cp ~/storage/downloads/character.2.dat ~/rr3/
```

Edit it with a tool ([save-file.md](../save-file.md)), e.g. into
`~/rr3/out.dat`, then put it back:

```sh
cp ~/rr3/out.dat ~/storage/downloads/out.dat
./rish -c 'cp /sdcard/Download/out.dat /sdcard/Android/data/com.ea.games.r3_row/files/doc/character.2.dat'
```

Start the game and check. If nothing changed, put the original back the same
way.

## 6. Back up all game data (before reinstalling)

Needed before the first install of a patched APK, which requires
uninstalling the game ([installing-details.md](installing-details.md)):

```sh
./rish -c 'cp -r /sdcard/Android/data/com.ea.games.r3_row /sdcard/Download/rr3-backup'
```

Restore after reinstalling (open the game once first so it creates its
folder, close it, then):

```sh
./rish -c 'rm -rf /sdcard/Android/data/com.ea.games.r3_row/files && cp -r /sdcard/Download/rr3-backup/files /sdcard/Android/data/com.ea.games.r3_row/'
```

`rm -rf` deletes the game's current data folder: double-check the path
before running it.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Permission denied` on `Android/data` from plain Termux | Expected on Android 11+. Use `./rish -c` or `su -c` |
| `rish`: "Shizuku is not running" | Start Shizuku again (needed after every reboot with wireless debugging) |
| `rish`: dex / permission error on Android 14+ | `chmod 400 ~/rish_shizuku.dex` |
| `cp: ... No such file` inside `rish` for a Termux path | The shell user can't see Termux's home; go through `/sdcard/Download/` |
| `unzip`: `caution: filename not matched` | That APK has no `lib/arm64-v8a/` (split install): use `split_config.arm64_v8a.apk` |
| Save copy is 0 bytes or `Permission denied` after a reinstall or restore | `files/doc` lost its group: [rish-guide-details.md](rish-guide-details.md) |
| md5 is not one of the known ones | Different build; the patches don't apply as-is |
