---
layout: page
title: Shizuku and Termux setup
permalink: /termux/
show_in_topbar: false
---

*Part of Project Resurrection's work on Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.*

---

A step-by-step guide, starting from nothing: install Shizuku, start it and
keep it working, then install Termux and let it use Shizuku through
`rish`. Then use it to back up your save, fix save copies that come out
empty, and save a crash log.

Problems? See [Known issues](/known-issues/) and the
[troubleshooting guide](/troubleshoot/).

**Why:** on Android 11 and newer, apps can't open `Android/data`, where
the game keeps its save and data. Shizuku gives Termux the same access a
computer has over USB, without root.

**You need:** Android 11 or newer, and Wi-Fi (for starting Shizuku;
it doesn't need internet). Android 10 or older: a normal file manager can open `Android/data`;
you don't need this guide. Have a Windows PC? [ADB from a Windows PC](/adb/)
does the same from the PC.

Paste **one line at a time**: lines pasted after a `./rish` command can be
swallowed.

## Part 1. Install and start Shizuku

1. **Install Shizuku** from the Play Store and open it. Allow its
   notifications when asked (the pairing code is typed into a
   notification).
2. **Turn on Developer options:** Settings → About phone → tap **Build
   number** 7 times (Xiaomi: **OS version**; Samsung: Software
   information → **Build number**).
3. **Connect to Wi-Fi**, then in Settings → System → **Developer options**
   turn on **Wireless debugging** and confirm.
4. **Pair (once):** in Shizuku tap **Pairing** (under *Start via Wireless
   debugging*). Then go to Developer options → Wireless debugging → **Pair
   device with pairing code**. A 6-digit code appears: pull down the
   notification bar and type it into Shizuku's notification. It should say
   pairing succeeded.
5. **Start:** back in Shizuku, tap **Start**. The top of Shizuku must say
   **Shizuku is running**.

## Part 2. Keep it working

- **After every reboot, Shizuku stops.** Turn on Wi-Fi and Wireless
  debugging, then tap **Start** in Shizuku again. No new pairing needed.
- In Developer options, turn on **Disable adb authorization timeout**, if
  your phone has it. Without it the pairing can expire after some days of
  not using it (untested whether needed).
- Settings → Apps → Shizuku → Battery: **Unrestricted** (or "Don't
  optimise"). Untested whether this matters on every phone.
- Xiaomi / Redmi / POCO: also turn on **USB debugging (Security
  settings)** in Developer options if Shizuku won't start (untested
  here).
- Once Shizuku is running, you can turn Wireless debugging back off.
  Shizuku keeps running until the next reboot (untested on every phone).

## Part 3. Install Termux

1. **Install Termux** from the Play Store and open it. If you already have
   Termux from F-Droid or GitHub, it won't update to the Play Store one
   (different signature): uninstall it first, or keep using it, but don't
   mix the two.
2. **Give it storage access** and accept the prompt:
   ```sh
   termux-setup-storage
   ```
   Afterwards `~/storage/downloads` is your `Download` folder.

## Part 4. Connect Termux to Shizuku (`rish`)

1. **Export rish.** In Shizuku: **Use Shizuku in terminal apps** →
   **Export files** → pick `Download`, make a folder `shizuku`, select it.
2. **Copy it into Termux:**
   ```sh
   cp ~/storage/downloads/shizuku/rish ~/storage/downloads/shizuku/rish_shizuku.dex ~/
   ```
3. **Prepare it:**
   ```sh
   cd ~ && sed -i 's/PKG/com.termux/' rish && chmod 700 rish && chmod 400 rish_shizuku.dex
   ```
4. **Allow Termux and test:**
   ```sh
   ./rish -c id
   ```
   Shizuku asks whether to allow Termux: tap **Allow all the time**. The
   output must start with `uid=2000(shell)`. In Shizuku, Termux is now
   listed under authorized applications.
5. **Check it can see the game's folder** (only if the game is
   installed):
   ```sh
   ./rish -c 'ls /sdcard/Android/data/com.ea.games.r3_row/files'
   ```
   A list of folders (`doc` among them) means everything works.

Done. What you can do with it: [Part 5](#part-5-back-up-your-save-and-login-key) to [Part 7](#part-7-save-a-crash-log).

## Part 5. Back up your save and login key

Close the game first (swipe it away). Then:
```sh
./rish -c 'mkdir -p /sdcard/Download/rr3-backup && cp /sdcard/Android/data/com.ea.games.r3_row/files/doc/* /sdcard/Download/rr3-backup/'
```
Check the sizes:
```sh
ls -l ~/storage/downloads/rr3-backup
```
`character.2.dat` (your save) should be about 4 MB, and
`prr_secret.dat` (your login key) should be there and not 0 bytes. A
0-byte file or `Permission denied`: see Part 6. (This exact backup command
is untested.)

**Never share `prr_secret.dat`** or the backup folder: anyone with that
file can log in as you. Keep the backup off public chats and uploads.

## Part 6. Save copies are 0 bytes / Permission denied

**Status:** confirmed on one phone; expected to work on any Android 11+
phone.

**Why:** the game's data folder gives new files a group (`1078`) that
`rish` and file managers can read. Deleting and recreating `files/doc`
(restoring a backup, extracting the `files` zip, ZArchiver) loses that, so
every file the game saves afterwards is private to the game.

1. **Check.** Close the game (swipe it away), then:
   ```sh
   ./rish -c 'ls -ln /sdcard/Android/data/com.ea.games.r3_row/files'
   ```
   Look at the `doc` line. Group `1078` (fourth column) and `drwxrws`:
   folder is fine. `2000 2000`, or `drwx` without the `s`: you have this
   problem.
2. **Fix:**
   ```sh
   ./rish -c 'chgrp 1078 /sdcard/Android/data/com.ea.games.r3_row/files/doc && chmod 2770 /sdcard/Android/data/com.ea.games.r3_row/files/doc'
   ```
   No output means it worked. Run step 1 again: `doc` now shows
   `drwxrws---` and `1078`.
3. **Let the game save.** Files saved before the fix stay unreadable.
   Open the game, play a race, close it.
4. **Copy the save:**
   ```sh
   ./rish -c 'cp /sdcard/Android/data/com.ea.games.r3_row/files/doc/character.2.dat /sdcard/Download/'
   ```
   It should be about 4 MB in `Download`.

Repeat step 2 after anything that recreates `files/doc` again. Avoid
deleting or recreating folders under `files/` with rish or ZArchiver.

## Part 7. Save a crash log

**Recorded a log with an older version of this page?** That recording had
no size limit and could grow to gigabytes: stop it with
`./rish -c 'pkill logcat'` and delete `Download/rr3-live.txt`.

1. **Right after the game closes** (any time before the phone reboots):
   ```sh
   ./rish -c 'logcat -b crash -d > /sdcard/Download/rr3-crash.txt'
   ```
2. **Check it has the game in it:**
   ```sh
   grep -c r3_row ~/storage/downloads/rr3-crash.txt
   ```
   More than `0`: the log is `Download/rr3-crash.txt`. `0` (or an empty file):
   it wasn't a native crash, go to step 3.

   **On b61 and later** (`[PRR b61…]` or newer in Settings) the game keeps
   its own log and crash report, with no Termux needed: start the game once
   more and send the newest `Download/RR3/rr3-crash-….zip`. Use step 3 only
   when the team asks for more.
3. **Record a log while playing** (only if the team asks for one, or
   the game's own log isn't there). Turn on **Acquire wakelock** in
   Termux's notification. Stop any old recording and clear the old log:
   ```sh
   ./rish -c 'pkill logcat'
   ```
   ```sh
   ./rish -c 'logcat -c'
   ```
   Then start recording:
   ```sh
   ./rish -c 'logcat -b main,system,events,crash -v time -f /sdcard/Download/rr3-live.txt -r 4096 -n 1'
   ```
   It keeps at most two files of 4 MB each (`rr3-live.txt` and
   `rr3-live.txt.1`), always the newest lines. Leave Termux running,
   switch to the game, make it close again, then go back to Termux and
   stop recording with **Ctrl+C** (Termux's extra-keys row: `CTRL`, then
   `c`).
4. **Make sure it stopped:**
   ```sh
   ./rish -c 'pkill logcat'
   ```
   No output is fine. If `rr3-live.txt` keeps growing after this, it is
   still recording: run it again, or restart the phone.
5. **Pack both files:**
   ```sh
   cd ~/storage/downloads && tar czf rr3-live.tar.gz rr3-live.txt*
   ```
   The log is `Download/rr3-live.tar.gz`.
6. **Clean up** after sending it:
   ```sh
   ./rish -c 'rm -f /sdcard/Download/rr3-live.txt* /sdcard/Download/rr3-live.tar.gz'
   ```

   The size limit (`-r 4096 -n 1`) through `rish`, and whether a recording
   keeps running after Termux is closed, are untested.

Send a log to the team **only when they ask, and only in private**.

## When it doesn't work

| What you see | Do this |
|---|---|
| No place to type the pairing code | Allow Shizuku's notifications (Settings → Apps → Shizuku → Notifications) and tap **Pairing** again. Still nothing: open Shizuku and Developer options side by side (split screen) |
| Pairing code rejected | The code changes each time the dialog opens. Open **Pair device with pairing code** again and type the new code quickly |
| **Start** fails or Shizuku says not running | Wi-Fi on? Wireless debugging on? Turn Wireless debugging off and on, then **Start** again. After a reboot this is always needed |
| `./rish -c id` waits or says it's not authorized | Shizuku must be running. In Shizuku → authorized applications, turn Termux on. Run it again |
| `rish: No such file or directory` / `Permission denied` running `./rish` | Run `cd ~` first, and redo Part 4 steps 2 and 3 |
| `cp: … No such file` in Part 4 step 2 | The export went elsewhere. Redo Part 4 step 1 and pick `Download/shizuku` |
| Nothing happens after pasting several lines | Paste one line, press Enter, wait, then the next |
| Termux won't install ("App not installed", conflict) | A Termux from F-Droid/GitHub is installed. Uninstall it first (this deletes Termux's home folder; redo Part 4) |
