# Termux and rish for players: save copy fix, crash logs (detailed)

A guide for players. With Termux and Shizuku (`rish`) set up
([termux-guide-details.md](termux-guide-details.md)), it uses them for two
things:

- **Save copies come out as 0 bytes / `Permission denied`** after the game
  was reinstalled and its data restored: why, how to check, how to fix
  (sections 1 and 4 to 8).
- **Saving a crash log** when the game closes (section 9).

Summary: [rish-guide.md](../rish-guide.md). Issue
[#59](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/59).

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).
> Package `com.ea.games.r3_row`.

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

## 0. Status (doc-folder fix)

| What | Status |
|---|---|
| Cause found and fix confirmed | Tom's phone, 2026-10-12 (after installing a re-signed test APK and restoring `files`) |
| Other phones | Not tested. Expected to work on Android 11+: group `1078` is Android's fixed group id for app external data folders (`ext_data_rw`), the same number on every phone |
| Root users | Same commands with `su -c` in place of `./rish -c` |

## 1. Why save copies fail

| Folder | Owner : group | Mode | Files the game writes inside get |
|---|---|---|---|
| `Android/data/com.ea.games.r3_row` and folders the game made | game uid (e.g. `10364`) : `1078` | `drwxrws---` (setgid) | group `1078` → `shell` can read them |
| `files/doc` recreated by `rish`/ZArchiver | `2000` (shell) : `2000` | `drwxrwx---` or similar, no setgid | the game's own private group, mode `660` → `shell` can't read them |

The `s` in `drwxrws` is the **setgid** bit: new files inherit the folder's
group. `rish` runs as the `shell` user (uid `2000`), which is in group
`1078` but not in the game's private group. ZArchiver with Shizuku also
works as `shell`. So once `files/doc` loses group `1078` and setgid, the
next save the game writes is invisible to both: `cp` fails with
`Permission denied`, and ZArchiver silently makes a 0-byte copy.

What recreates the folder:

- restoring a backup with `rm -rf .../files && cp -r ...` ([commands.md](../commands.md) template 5);
- deleting `files` and extracting the `files` zip ([installing-details.md](installing-details.md));
- deleting or moving `doc` (or `files`) with ZArchiver.

The copy itself works right after the restore (the old save was copied in
by `shell`); it breaks after the game saves the first time.

## 2. Set up Termux (once)

Moved to [termux-guide-details.md](termux-guide-details.md) (sections 6
and 7): installing Termux and `termux-setup-storage`.

## 3. Set up Shizuku and rish (once)

Moved to [termux-guide-details.md](termux-guide-details.md) (sections 2
to 7): installing Shizuku, pairing and starting it over Wireless
debugging, keeping it running, exporting `rish` and authorizing Termux.
The test is the same: `./rish -c id` must print `uid=2000(shell)`.

Rules for using `rish`:

- Run it as `./rish` from `~` (Termux's home, where you start).
- **Paste one line at a time.** Text pasted after a `./rish` line can be
  swallowed as its input and never run.
- `rish` can't see Termux's home folder; pass files through
  `/sdcard/Download/`.

## 4. Check the folder

Close the game first (swipe it away from recent apps).

```sh
./rish -c 'ls -ln /sdcard/Android/data/com.ea.games.r3_row/files'
```

Example of a broken `doc` next to healthy folders (numbers other than
`1078` and `2000` differ per phone):

```
drwxrws--- 2 10364 1078 3452 2026-10-12 17:50 .depot
drwxrws--- 4 10364 1078 3452 2026-10-12 17:50 apk
drwxrwx--- 2  2000 2000 3452 2026-10-12 18:02 doc
drwxrws--- 2 10364 1078 3452 2026-10-12 17:50 mb
```

| `doc` shows | Meaning |
|---|---|
| group `1078` and `drwxrws` | Folder fine. If copies still fail, see Troubleshooting |
| `2000 2000`, or no `s` in the group part | This problem: go to step 5 |

To see which files are affected:

```sh
./rish -c 'ls -ln /sdcard/Android/data/com.ea.games.r3_row/files/doc'
```

Files with a group other than `1078` (the game's own number) can't be
copied.

## 5. Fix

```sh
./rish -c 'chgrp 1078 /sdcard/Android/data/com.ea.games.r3_row/files/doc && chmod 2770 /sdcard/Android/data/com.ea.games.r3_row/files/doc'
```

| Part | What it does |
|---|---|
| `chgrp 1078 .../files/doc` | Gives the folder group `1078` back |
| `chmod 2770 .../files/doc` | `2` = setgid, so new files inherit group `1078`; `770` = full access for owner and group, none for others (the same as the game's own folders) |
| `&&` | Runs `chmod` only if `chgrp` worked |

No output means success. Run the check from step 4 again: `doc` must now
show `drwxrws---` and group `1078`.

The fix changes the folder only; files already in it keep their wrong
group. They are fixed when the game writes them again (next step). `rish`
can't `chgrp` them itself: they belong to the game's uid, and only a file's
owner (or root) can change its group.

## 6. Let the game save, then copy

1. Open the game, play a race (or change a setting), close it.
2. Check the save's group is `1078` now:
   ```sh
   ./rish -c 'ls -ln /sdcard/Android/data/com.ea.games.r3_row/files/doc'
   ```
3. Copy it out:
   ```sh
   ./rish -c 'cp /sdcard/Android/data/com.ea.games.r3_row/files/doc/character.2.dat /sdcard/Download/'
   ```
   `Download/character.2.dat` should be about 4 MB.

## 7. Other folders

Only `files/doc` has failed so far. If another folder under `files/` shows
`2000 2000` in step 4 and something in it can't be copied, use the same
command with that folder's name, for example `files/mb`:

```sh
./rish -c 'chgrp 1078 /sdcard/Android/data/com.ea.games.r3_row/files/mb && chmod 2770 /sdcard/Android/data/com.ea.games.r3_row/files/mb'
```

## 8. Avoiding it

- Don't delete or recreate folders under `files/` with `rish` or
  ZArchiver if you can avoid it; copy files into the existing folders.
- When you must (restoring a backup, extracting the `files` zip), run the
  fix right afterwards, before starting the game. It is also template 4b in
  [commands.md](../commands.md).

## 9. Save a crash log

`logcat` is Android's log. The `crash` buffer keeps native crash reports
(a crash inside the game's library, the usual kind with a patched
library) until the phone reboots. Reading it needs the `shell` user, which
is why it goes through `rish`.

### 9a. After a crash

Right after the game closes, or any time before the phone reboots:

```sh
./rish -c 'logcat -b crash -d > /sdcard/Download/rr3-crash.txt'
```

| Part | What it does |
|---|---|
| `logcat -b crash` | Reads only the crash buffer |
| `-d` | Prints what is there and exits (without it, `logcat` keeps waiting for new lines) |
| `> /sdcard/Download/rr3-crash.txt` | Writes it to `Download`; the `>` runs inside `rish`, so the `shell` user writes the file |

Check that it contains the game:

```sh
grep -c r3_row ~/storage/downloads/rr3-crash.txt
```

A number above `0`: it has an RR3 crash. Share `Download/rr3-crash.txt`.
The crash report starts with `*** *** ***` and a line naming
`>>> com.ea.games.r3_row <<<`, followed by `backtrace:`; reading it is in
[crash-logs-details.md](crash-logs-details.md).

`0` or an empty file: the game didn't crash natively. Android killed it
(often out of memory) or it closed itself. Then record a log while it
happens (9b).

### 9b. Record a log while playing

1. Pull down Termux's notification and tap **Acquire wakelock**, so
   Android doesn't stop Termux while the game is in front.
2. Stop any recording still running (an older one may never have
   stopped), then clear the old log, so the file holds only this session:
   ```sh
   ./rish -c 'pkill logcat'
   ```
   ```sh
   ./rish -c 'logcat -c'
   ```
3. Start recording:
   ```sh
   ./rish -c 'logcat -b main,system,events,crash -v time -f /sdcard/Download/rr3-live.txt -r 4096 -n 1'
   ```

   | Part | What it does |
   |---|---|
   | `-b main,system,events,crash` | Apps' messages, Android's own (including why it killed an app), events, crashes |
   | `-v time` | A date and time on every line, to find the moment it closed |
   | `-f /sdcard/Download/rr3-live.txt` | Writes to the file instead of the screen. Nothing shows in Termux while it records |
   | `-r 4096` | Starts a new file when this one reaches 4096 KB (4 MB). Only works with `-f` |
   | `-n 1` | Keeps one older file (`rr3-live.txt.1`) and deletes anything older, so the recording never uses more than about 8 MB and always holds the newest lines |

   Without `-r`/`-n` (this guide before 2026-11-26) the file had no limit:
   one recording reached about 1.5 GB. Untested: `-r`/`-n` through `rish`
   on Android 13–16.
4. Switch to the game and do what makes it close. Note the time.
5. Back in Termux, stop recording: **Ctrl+C** (tap `CTRL` in the
   extra-keys row, then `c`).
6. Make sure it stopped. Ctrl+C stops `rish`, but whether it always stops
   the `logcat` running on the phone's side is untested, and swiping
   Termux away instead may leave it recording:
   ```sh
   ./rish -c 'pkill logcat'
   ```
   If `rr3-live.txt` keeps growing after this, run it again or restart the
   phone.
7. Pack both files:
   ```sh
   cd ~/storage/downloads && tar czf rr3-live.tar.gz rr3-live.txt*
   ```
   Share `Download/rr3-live.tar.gz`, in private. Say the time it closed.
8. Turn the wakelock off again in Termux's notification, and after sending
   delete the files (made by `shell`, so through `rish`):
   ```sh
   ./rish -c 'rm -f /sdcard/Download/rr3-live.txt* /sdcard/Download/rr3-live.tar.gz'
   ```

On b59 and later the game keeps its own log and crash report
([game-log.md](../game-log.md)); record a live log only when that isn't
enough (offline play has no game log, and builds before b59 don't have it).

What to look for in it: lines with `r3_row` around that time, `lowmemorykiller`
or `Killing ... com.ea.games.r3_row` (killed for memory), `am_proc_died` /
`am_kill` in the events, or `FATAL` / `AndroidRuntime` (a Java crash).
More, and known crashes: [crash-logs-details.md](crash-logs-details.md).

## Troubleshooting

| Problem | Fix |
|---|---|
| `./rish: No such file or directory` | You're not in `~`, or step 3.4 didn't copy it. Run `cd ~` and `ls`; `rish` must be listed |
| `rish`: "Shizuku is not running" / "Server is not running" | Start Shizuku again (after every reboot) |
| `rish`: dex / permission error on Android 14+ | `chmod 400 ~/rish_shizuku.dex` |
| `rish` command seems to do nothing, next lines didn't run | Lines were swallowed. Paste one line at a time |
| `chgrp: ... Operation not permitted` | The folder wasn't made by `shell`, or the path is wrong. Check the path and the step 4 output |
| `Permission denied` on `Android/data` from plain Termux (without `./rish -c`) | Expected on Android 11+. Run it through `./rish -c '...'` |
| Copy still 0 bytes after the fix | The game hasn't written the file again yet: step 6.1, then check its group (6.2) |
| Crash log empty or `grep -c` says `0` | Not a native crash, or the phone rebooted since. Record a live log (9b) |
| Live log stops early / is cut off | Termux was stopped in the background: turn on **Acquire wakelock** (9b.1), or exclude Termux from battery optimisation |
| `rr3-live.txt` keeps growing, or is hundreds of MB | A recording is still running (an older one without the size limit, or Termux was swiped away): `./rish -c 'pkill logcat'`, then delete the file; restart the phone if it still grows |
| `logcat: Unable to open log device` / `Permission denied` without `rish` | `logcat` needs the `shell` user; run it through `./rish -c` |
| `doc` looks fine but copies fail | Something else; report the step 4 output for `files` and `files/doc` |

---

Summary: [rish-guide.md](../rish-guide.md). Every detailed doc is in
[`details/`](./).
