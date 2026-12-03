# Termux and rish for players: save copy fix, crash logs (summary)

A step-by-step guide for players: with Termux and Shizuku (`rish`) set up
([termux-guide.md](termux-guide.md)), use them to fix save copies that come out as **0
bytes / `Permission denied`** after a reinstall, and to **save a crash log**
when the game closes. Detailed version (why, every step explained,
troubleshooting): [details/rish-guide-details.md](details/rish-guide-details.md)
(every detailed doc is in [`details/`](details/)). Issue
[#59](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/59).

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

Paste **one line at a time**: lines pasted after a `./rish` command can be
swallowed.

## Part 1. Set up Termux and rish (once)

Install Shizuku and Termux and connect them: follow
[termux-guide.md](termux-guide.md) (also on the PRR site at
<https://site.example.org/termux>). When `./rish -c id` starts with
`uid=2000(shell)`, come back here.

## Part 2. Save copies are 0 bytes / Permission denied

**Status:** confirmed on one phone (Tom's, 2026-10-12). Expected to work on
any Android 11+ phone (group `1078` is Android's standard group for app
data folders), not yet tested elsewhere.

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

## Part 3. Save a crash log

**Recorded a log with an older version of this guide?** That recording had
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
   More than `0`: share `Download/rr3-crash.txt`. `0` (or an empty file):
   it wasn't a native crash, go to step 3.

   **On b61 and later** (`[PRR b61…]` or newer in Settings) the game keeps
   its own log and crash report, with no Termux needed: start the game once
   more and send the newest `Download/RR3/rr3-crash-….zip`
   ([game-log.md](game-log.md)). Use step 3 only when that isn't enough.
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
   Share `Download/rr3-live.tar.gz` with the team, in private.
6. **Clean up** after sending it:
   ```sh
   ./rish -c 'rm -f /sdcard/Download/rr3-live.txt* /sdcard/Download/rr3-live.tar.gz'
   ```

   The size limit (`-r 4096 -n 1`) through `rish`, and whether a recording
   keeps running after Termux is closed, are untested.

Reading the log and known crash causes: [crash-logs.md](crash-logs.md).

---

Detailed version: [details/rish-guide-details.md](details/rish-guide-details.md).
Every detailed doc is in [`details/`](details/).
