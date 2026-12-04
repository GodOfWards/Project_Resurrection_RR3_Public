# Move from EA's game, keeping the game data (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Player guide: switch from EA's Play Store Real Racing 3 (14.0.1) to our
APK without downloading the game data again, by phone (Shizuku +
ZArchiver) or from a Windows PC (ADB). Source of the PRR site's
`/migrate/` page ([website/migrate.markdown](website/migrate.markdown),
the same text). Why each step, and what is untested:
[details/migrate-details.md](details/migrate-details.md). Coming from
`develified.apk` or one of our builds: `/getting_started`
([website/getting_started.markdown](website/getting_started.markdown)).
Written 2026-12-03 (Tom: vanilla = EA's Play Store 14.0.1; ZArchiver's
copy out of `Android/data` is a full copy).

<!-- page starts -->

Coming from **EA's Real Racing 3 from the Play Store (version 14.0.1)**
with its game data already downloaded? This guide keeps that data (about
7–9 GB) and your save while you switch to our APK, so the game doesn't
have to download everything again.

**Status: untested as a whole.** Each step follows our other guides, but
nobody has done this exact move yet. If a step doesn't match what you
see, tell us.

**Already on a develified build?** You don't need this page: see
[Getting started](website/getting_started.markdown).

**Jump to:** [Before you start](#before-you-start) ·
[A. On the phone (Shizuku + ZArchiver)](#a-on-the-phone-shizuku--zarchiver) ·
[B. From a Windows PC (ADB)](#b-from-a-windows-pc-adb) ·
[Check](#check) · [When it doesn't work](#when-it-doesnt-work)

## Why you have to move the data

Our APK is signed with a different key from EA's, so Android won't
install it as an update: you have to uninstall EA's game first. Uninstalling
deletes the game's whole folder, `Android/data/com.ea.games.r3_row`, with
the data and your save in it. So you copy that folder somewhere safe
first, then copy it back after installing our APK.

## Before you start

1. **Check the version.** Android **Settings → Apps → Real Racing 3**:
   the version must be **14.0.1**. An older version's data may not match
   our build: on an older version, skip this guide. Back up only
   `files/doc` ([Getting started](website/getting_started.markdown), 1.2), uninstall,
   install our APK, and let the game download its data.
2. **Check the folder's size.** It's the space you need (see each way
   below). On the phone: ZArchiver, long-press the folder,
   **Properties**. From a PC:
   `adb shell du -sh /sdcard/Android/data/com.ea.games.r3_row`.
3. **Download our APK** from [Getting started](website/getting_started.markdown).
4. **Close the game** (swipe it away).

Only the `files` folder inside `com.ea.games.r3_row` matters: it holds the
game data and, in `files/doc`, your save (`character.2.dat`). EA's game
has no login key of ours yet; our APK makes one on its first start.

## A. On the phone (Shizuku + ZArchiver)

You need Shizuku running ([Shizuku and Termux setup](termux-guide.md), Parts 1
and 2; Termux itself isn't needed here) and
[ZArchiver](https://play.google.com/store/apps/details?id=ru.zdevs.zarchiver).
**Free space: the folder's size.** ZArchiver makes a full copy each way.

1. **Give ZArchiver access.** Open `Android/data` in ZArchiver. When it
   asks how to open the folder, choose **Shizuku**, and allow ZArchiver
   in Shizuku's prompt.
2. **Copy the data out.** In the phone's main storage, make a folder
   `RR3-backup`. In `Android/data`, long-press `com.ea.games.r3_row` →
   **Copy**, open `RR3-backup` → **Paste**. Wait until it finishes, then
   compare the size (**Properties**) with the original.
3. **Uninstall** EA's Real Racing 3, then **install our APK**.
4. Turn on **airplane mode**, open the game once (it makes its folders
   without starting the full download), then close it (swipe it away).
   Stay in airplane mode.
5. **Copy the game data back.** Open
   `RR3-backup/com.ea.games.r3_row/files`. Select everything **except
   `doc`** → **Copy**. Open `Android/data/com.ea.games.r3_row/files` →
   **Paste**, and replace when asked.
6. **Copy your save back.** Open
   `RR3-backup/com.ea.games.r3_row/files/doc`, select **the files
   inside** → **Copy**, open the game's `files/doc` → **Paste**, replace
   when asked. Never copy, delete or replace the `doc` folder itself:
   that breaks later save backups (see [When it doesn't work](#when-it-doesnt-work)).
7. Go to [Check](#check). Once it works, delete `RR3-backup`.

## B. From a Windows PC (ADB)

You need ADB set up and the phone connected
([ADB from a Windows PC](adb-guide.md), Parts 1 and 2), our APK in `C:\RR3\apk`
([ADB from a Windows PC](adb-guide.md), Part 3 steps 1 and 2).
**Free space: the folder's size on the PC, and twice that on the phone**
(the copy goes through `Download` first). PowerShell, one line at a time,
in `C:\RR3`.

1. **Copy the data to the PC** (takes a while):
   ```powershell
   adb shell am force-stop com.ea.games.r3_row
   ```
   ```powershell
   adb pull /sdcard/Android/data/com.ea.games.r3_row/files C:\RR3\vanilla
   ```
   Check that `C:\RR3\vanilla\doc\character.2.dat` is there (about 4 MB).
2. **Uninstall EA's game and install ours:**
   ```powershell
   adb uninstall com.ea.games.r3_row
   ```
   ```powershell
   adb install apk\rr3-b62.apk
   ```
3. Turn on **airplane mode**, open the game once (it makes its folders
   without starting the full download), then close it. Stay in airplane
   mode.
4. **Copy it to the phone's `Download`** (takes a while):
   ```powershell
   adb push C:\RR3\vanilla /sdcard/Download/rr3-files
   ```
5. **Copy it into the game's existing `files` folder**, then remove the
   copy in `Download`:
   ```powershell
   adb shell 'cp -r /sdcard/Download/rr3-files/. /sdcard/Android/data/com.ea.games.r3_row/files/'
   ```
   ```powershell
   adb shell rm -r /sdcard/Download/rr3-files
   ```
   This copies into the existing folders, `doc` included, so the folder
   itself stays the game's.
6. Go to [Check](#check). Once it works, you can delete `C:\RR3\vanilla`.

## Check

1. Turn airplane mode **off** and open the game. It downloads only our
   newer data on top (update pack, music, online car groups): small
   compared with the full download. Let it finish.
2. Your progress is there, and **Settings** shows `[PRR b62-stable]` (or
   newer) and a Player ID (not `CCDI0`).
3. Make your first backup of `files/doc` now: it holds your new login key
   (`prr_secret.dat`). [Getting started](website/getting_started.markdown), 1.2.

## When it doesn't work

| What you see | Do this |
|---|---|
| Out of space while copying | Free space. On the phone, way A needs half the space of way B |
| "App not installed" | EA's game is still installed: uninstall it first (after the copy) |
| The game downloads everything again | The data didn't land in the game's `files` folder, or it isn't from 14.0.1: check the path and the version |
| Your progress is gone | The save didn't come back: copy the files from your backup's `files/doc` again (step 6 / step 5), with the game closed |
| Save copies are 0 bytes or "Permission denied" later | The `doc` folder was replaced: the fix is in [rish-guide.md](rish-guide.md#part-2-save-copies-are-0-bytes--permission-denied) or [ADB from a Windows PC](adb-guide.md) Part 6 |
| Player ID `CCDI0` | See [Known issues](known-issues-players.md) |
