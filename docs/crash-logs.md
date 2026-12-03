# Crash logs (summary)

How to save the crash log when the game closes unexpectedly. Detailed
version (reading the log, which patch is at fault):
[details/crash-logs-details.md](details/crash-logs-details.md) (every detailed doc is in [`details/`](details/)).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## First: the game's own log (b59 and later)

Builds b59 and later (`[PRR b59…]` or newer in Settings) keep their own
log and write a crash report ([game-log.md](game-log.md)). No Shizuku or
Termux needed:
1. After the crash, start the game once more (the report is written at
   the start).
2. Share the newest `Download/RR3/rr3-crash-….zip` (Android 10+). On
   Android 8–9 it's in `Android/media/com.ea.games.r3_row/prr-log/`. It
   also says when Android closed the game for memory.
3. For a problem that didn't close the game, share
   `Android/media/com.ea.games.r3_row/prr-log/rr3-log.txt` before starting
   the game again.

Use the steps below only when that isn't enough: older builds, offline
play (no game log), or when the team asks for Android's own log.

## Android's crash log (Shizuku + Termux, no root)

Set up `rish` first ([termux-guide.md](termux-guide.md)). Then, after the
crash (before rebooting the phone):

```sh
./rish -c 'logcat -b crash -d > /sdcard/Download/rr3-crash.txt'
```

Share `Download/rr3-crash.txt`.

## Empty crash log: record a log while playing

If `rr3-crash.txt` has nothing from RR3 at the time the game closed, it
wasn't a native crash: Android killed the game (usually out of memory) or
the game closed itself. Record the log while it happens, with the **size
limit**: steps in [rish-guide.md](rish-guide.md#part-3-save-a-crash-log),
Part 3 step 3. In short (keep Termux awake with "Acquire wakelock"):

```sh
./rish -c 'pkill logcat'
```
```sh
./rish -c 'logcat -c'
```
```sh
./rish -c 'logcat -b main,system,events,crash -v time -f /sdcard/Download/rr3-live.txt -r 4096 -n 1'
```

Make it close, then Ctrl+C, `./rish -c 'pkill logcat'` to be sure it
stopped, and pack both files:

```sh
cd ~/storage/downloads && tar czf rr3-live.tar.gz rr3-live.txt*
```

Share `Download/rr3-live.tar.gz`, then delete the files
(`./rish -c 'rm -f /sdcard/Download/rr3-live.txt* /sdcard/Download/rr3-live.tar.gz'`).

**Never record without the size limit** (`-r 4096 -n 1`): the old version
of these steps (`… > rr3-live.txt &`, stopped with `kill %1`) had no limit,
and a recording left running reached about 1.5 GB (2026-11-26). If an old
`rr3-live.txt` is still there, stop it with `./rish -c 'pkill logcat'` and
delete it. The limit through `rish` is untested on Android 13–16.

From a Windows PC instead: [adb-guide.md](adb-guide.md) Part 7.

## Game closes after every race

Reported by another player (Samsung Galaxy A14 5G, Exynos, Mali, 2026-10-14):
the game closes when a race is finished or quit instead of returning to the
menu. Build: our v0.3.0 (`b06`), which Tom has used without this problem.
Its patches don't run when a normal race ends (Time Trial laps only runs in
Time Trial; store and drive cost run in menus), so a patch is unlikely.
Switching to our build needs an uninstall, reinstall and a restore of
`files/` by hand, which makes the restored data the main suspect. Not solved
yet. At the end of a race the game writes the save
(`files/doc/character.2.dat`) and leaves the track, so check, in order:

1. Which APK/build is installed (`develified.apk` or a patched build:
   [builds.md](builds.md)).
2. Free storage space (a failed save write is a likely trigger).
3. Whether the save in `files/doc` was replaced or restored by hand; try
   the game once with its own fresh save.
4. Capture `rr3-crash.txt` right after it closes; if empty, the live log
   above.

---

Detailed version: [details/crash-logs-details.md](details/crash-logs-details.md). Every detailed doc is in
[`details/`](details/).
