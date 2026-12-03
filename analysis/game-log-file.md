# A log file the game keeps itself (research, 2026-11-17)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Question (Tom, 2026-11-17): can the game write its own log to a file a
player can reach with a normal file manager and send to a helper, including
after a crash? Today a log needs logcat over adb, or Termux + Shizuku
([crash-logs.md](../docs/crash-logs.md)).

**Status 2026-11-18:** built as `tools/rr3_log_dex.py` v1 and
`tools/rr3_tombstone.py` ([docs/game-log.md](../docs/game-log.md)), in no
build, not tested on a phone. Two changes from the spec in §9 came up while
writing it:
- the tombstone keeps everything except its own copy of the logcat lines
  (field 18, unmasked; the masked lines are in `report.txt`);
- offline mode (`rr3_offline.py`) never calls `GetDeviceMacAddress()`, so
  there is no log in offline mode.

Issue #904. Research only: from the docs, the develified lib, the dex
string tables (`game/dex/`) and Android's published rules. Nothing is
built or tested on a phone.

## Short answer

Use a small dex class, `PrrLog`, put into `classes2.dex` the same way as
`attest-dex` and `updater-dex`. It needs no manifest change and no lib
change, so it uses no patch site and no code cave.

1. **Live log.** A background thread runs `logcat` for the game's own
   process. It masks private data and writes
   `Android/media/com.ea.games.r3_row/prr-log/rr3-log.txt`: one file per
   session, cut off at 2 MB, the last 3 sessions kept (§9).
2. **Crash report at the next start.** On Android 11+, `ApplicationExitInfo`
   says why the last session ended. On Android 12+, for a native crash, it
   also hands over the tombstone. `PrrLog` writes a crash report next to
   the log.

A lib hook (b) and our own signal handler (c2) aren't needed.

## 1. Facts found

**Manifest** (develified, from
updater-dex-details.md):
- targetSdk 36, minSdk 26;
- `WRITE_EXTERNAL_STORAGE` with a `maxSdkVersion`;
- EA's `androidx.core.content.FileProvider`.

**Lib** (`libRealRacing3.so`, develified):
- It logs through liblog: 347 `bl __android_log_print` (PLT 0x1e17b60)
  and 15 `bl __android_log_vprint` (0x1e17ed0). So native lines reach
  logcat, and a logcat reader catches them with no lib hook.
- `sigaction` has 84 call sites and `signal` 8; the lib's symbols are
  stripped, so whose handlers they install is not traced. Some library
  inside the lib already installs signal handlers, so a handler of ours
  would have to chain with them.
- Crash-related strings are in the lib, and the debug menu
  ([debug-menu-entries.md](debug-menu-entries.md)) has two matching
  entries:
  - `Java_com_firemint_realracing_MainActivity_initialiseCrashlytics`,
    `addCrashlyticsLogEvent`, `setCrashlytics*`;
  - `System › Show Crashlytics Log` (item 218, 0xa68e50);
  - `System › Test Crash - Native` (item 219, 0xa69018). It gives a
    ready-made native crash for testing.

**Dex:**
- **`classes3.dex`:** Firebase Crashlytics 18.5.0 with the NDK part
  (`.com.google.firebase.crashlytics-ndk`, "Crashlytics Exception
  Handler").
- **`classes2.dex`:**
  - `Lcom/google/firebase/crashlytics/FirebaseCrashlytics;`;
  - `CheckInitialiseCrashlytics`;
  - `setDefaultUncaughtExceptionHandler`;
  - `Landroid/app/ApplicationExitInfo;`;
  - `getHistoricalProcessExitReasons`;
  - `getExternalMediaDirs` (in `classes.dex`);
  - `Lcom/firemint/realracing/MainActivity;`.

  Crashlytics' own files are in the app's internal storage, which a
  player can't reach. Its EA project is dead, so it uploads nowhere.

**Private data in the lib's format strings** (whether a release build
prints them is not checked):
- `CC: AUTH INFO [MemberId: %u], [Token: %s] [NewAuthTokenTimeout: %d] ...`
- `CC Changing Authenticator (%s) - ID: %s Name: %s Token: %s`
- `Firebase auth token : %s`
- `device UID: %s`
- `Authorization: %s4-HMAC-SHA256 Credential=%s/...`,
  `Proxy-Authorization: Basic %s`
- `Expected IP address = %s`

On the Java side, `attest-dex` logs only `attest: ok, token until <time>`
or `attest: refused, <reason>` (tag `PRR`), with no secret.

## 2. Where to write

| Place | Permission needed | Can the player reach it? | Notes |
|---|---|---|---|
| `Android/media/com.ea.games.r3_row/` (`Context.getExternalMediaDirs()`) | none, on every API level | yes. Android 11+ blocks only `Android/data` and `Android/obb` for file managers. | Plain `File` writes, so appending and rotating is easy. Deleted with the app. `getExternalMediaDirs` is deprecated since API 30 but still works. |
| `Download/` through `MediaStore.Downloads` | none on Android 10+ (API 29); Android 8–9 need `WRITE_EXTERNAL_STORAGE` granted at run time | yes, in every file manager's Downloads | Writes go through a content URI, which is awkward for a live log that keeps growing. Good for one-off copies (a crash report). Whether the files stay after uninstall is not checked. |
| Share button (`FileProvider` + `ACTION_SEND`) | none | yes, straight into WhatsApp, Discord or mail | Needs UI: a dialog or a debug-menu entry. EA's provider authority and paths are not read yet, and we could add our own. |
| `Android/data/com.ea.games.r3_row/` | none to write | **no** on Android 11+ without Shizuku, adb or a PC | Today's game data folder. |

**Recommended:** `Android/media/com.ea.games.r3_row/prr-log/`. Optionally,
a copy of each crash report goes to `Download/` (Android 10+), so a player
who only looks in Downloads finds it.

## 3. How to capture

### (a) Dex side: a `logcat` thread (recommended)

`PrrLog.start()` is hooked like `PrrAttest.start()` and `PrrUpdate.start()`:
one guarded `invoke-static` at the top of `GetInfo.GetDeviceMacAddress()`
(see updater-dex.md). The thread then:
- runs `logcat -v threadtime --pid=<own pid>` (API 24+) with
  `Runtime.exec`. Since Android 4.1 an app reads its own lines without
  `READ_LOGS`; Android 13's log-access dialog is only for `READ_LOGS`;
- reads line by line, masks them (§4), and writes with a small buffer,
  flushed about every second;
- stops writing at 2 MB; at the next start the file becomes
  `rr3-log.1.txt` (decided spec: §9);
- writes a header: build tag, Android version, model, member id, start
  time.

`logcat -d` first prints what the buffer already holds, so lines logged
before the hook ran are kept (as long as the buffer hasn't wrapped).

**On a native crash** the file has every line up to the crash, except
perhaps the last second: Android kills the whole process group, our
`logcat` child included. The next-start report (c1) fills that gap.

### (b) Lib side: hook `__android_log_print` / `__android_log_vprint`

All 362 call sites go through two PLT stubs, so a hook is two branches
plus a cave holding the formatting and file I/O in asm.
- It needs patch sites and a cave (`tables/lib-patch-sites.csv`,
  `lib-code-caves.csv`).
- A bug in it crashes the game.
- It catches native lines only, which (a) already gets.

**Not recommended.** It only makes sense if (a) turns out to be blocked on
some phones (see §7).

### (c) Crash capture

**(c1) At the next start, with `ApplicationExitInfo` (recommended).**
`ActivityManager.getHistoricalProcessExitReasons(pkg, 0, 5)` (API 30) gives
each recent exit's reason:
- `REASON_CRASH_NATIVE`, `REASON_CRASH` (Java), `REASON_ANR`;
- `REASON_LOW_MEMORY`, `REASON_SIGNALED`;
- `REASON_USER_REQUESTED`, ...

It also gives the description, time and pss/rss. For a native crash on
API 31+, `getTraceInputStream()` gives the tombstone, in Android's
`Tombstone` protobuf format.

`PrrLog` writes `rr3-crash-<time>.txt` for each exit it hasn't reported
yet (it keeps the last reported timestamp in `files/doc/prr_log.dat`). The
file holds:
- the reason and description;
- `logcat -d -b main,crash` from the same uid, i.e. the end of the
  previous process's log;
- the tombstone.

This also explains the "game closes, crash log empty" case from
[crash-logs.md](../docs/crash-logs.md): `REASON_LOW_MEMORY` means Android
killed the game for memory.

Two ways to handle the tombstone:
- write it raw as `.pb`, and helpers decode it with a `tools/` script
  (small dex, extra step for helpers);
- decode the backtrace frames in Java with a hand-written protobuf reader
  of about 100 lines (bigger dex, readable at once).

On Android 8–10 there is no `ApplicationExitInfo`. There, the next start
only dumps `logcat -d -b crash` from the same uid, if it is still in the
buffer.

**(c2) Our own signal handler.** Some library in the lib already installs
handlers (84 `sigaction` calls), and Crashlytics NDK is in the APK.
Getting the order and chaining right is fragile, and (c1) gives Android's
own tombstone without it. **Not recommended.**

| | (a) logcat thread | (b) lib hook | (c1) ExitInfo | (c2) signal handler |
|---|---|---|---|---|
| Code | Java/smali, ~200 lines | asm in a cave | Java, ~100 lines (+ ~100 to decode the tombstone) | native |
| Lib patch sites / caves | none | yes | none | yes |
| Manifest change | none | none | none | none |
| Risk to the game | low (own thread, try/catch) | medium | low | high |
| Java lines | yes | no | the end of the last session | no |
| Native lines | yes | yes | the end of the last session | no |
| Native crash backtrace | no | no | yes (Android 12+) | yes |
| Killed for memory / ANR | lines only | no | yes, with the reason | no |

## 4. Size, privacy, cost

- **Size:** two files of about 2 MB (live log), plus crash reports (the
  last 5 kept, each ≤ 1 MB). Under 10 MB in all.
- **Masking**, line by line, before anything is written:
  - the value after `Token:`, `token :`, `Authorization:`,
    `Proxy-Authorization:`, `device UID:` → `***`;
  - IPv4 and IPv6 addresses → `x.x.x.x`;
  - the `prr_secret.dat` and `prr_att.dat` values and the Android id
    (`Settings.Secure.ANDROID_ID`) as literal strings → `***`;
  - member id: **open**. Helpers need it to match the player's
    `cc.log` lines, and it is a game account id, not a phone id.
- **Cost:** one extra `logcat` process (a few MB of memory), a regex pass
  per line, and a few KB/s of writes while the game is chatty. Battery
  impact is not measured. `logcat` blocks while the game is idle, so
  there is no polling.

## 5. On or off

| Choice | For | Against |
|---|---|---|
| Always on, with the cap | The log exists when it's needed, including the first crash. | Small battery and storage cost for everyone. |
| Opt-in (file flag, or a debug-menu entry) | No cost for players who don't need it. | The crash that matters has already happened; the player has to reproduce it. |
| Turned on by CC per member (e.g. a field in the attest answer) | Helpers switch it on for one player. | Needs a CC change; the first crash is still missed. |

Leaning: always on. Opt-in loses the crash we want, and the cap keeps the
cost small. Even with the live log off, (c1) runs once at start and costs
nothing during play, so it can stay on.

## 6. Precedent in the repo

- **`tools/rr3_attest_dex.py` and `tools/rr3_updater_dex.py`:** they patch
  a baksmali'd `classes2.dex`: a class from `tools/<x>-dex/`, plus one
  guarded call at the top of `GetDeviceMacAddress()`. A new
  `tools/rr3_log_dex.py` would follow them exactly: a versioned smali class
  with its md5, `check` / `apply` / `--restore`, `dex_contents()` →
  `log-dex@v1`, and a test in `tools/tests/`.
- **Manifest:** b58 added `REQUEST_INSTALL_PACKAGES` and
  `UPDATE_PACKAGES_WITHOUT_USER_ACTION` with `rr3_updater_dex.py manifest`.
  The log needs no permission: `Android/media`, MediaStore `Download/` on
  API 29+, own-process `logcat` and `ApplicationExitInfo` all work without
  one.

## 7. Untested assumptions (phone checks)

1. An app targeting SDK 36 can still `exec("logcat")` and read its own
   lines on Android 13–16, with no `READ_LOGS` and no log-access dialog.
2. At the next start, `logcat -d` returns the previous process's lines,
   because logd filters by uid, not pid.
3. The `-b crash` lines from a native crash are readable by the app
   (same uid).
4. `getTraceInputStream()` gives the tombstone for `REASON_CRASH_NATIVE`
   on the A15 and A32.
5. Some OEMs (MIUI/HyperOS, some Huawei) turn app logging off by default
   or limit `logcat`.
6. Release builds really print the private format strings in §1.
7. `Android/media/com.ea.games.r3_row/` shows in Samsung My Files and
   Files by Google on Android 14+.
8. Crashlytics, initialised by the game against a dead project, doesn't
   interfere. Its own breadcrumb log (`addCrashlyticsLogEvent`, shown by
   `System › Show Crashlytics Log`) is a second source of game events,
   not traced here.

Test once built: open the debug menu → `System › Test Crash - Native`,
start the game again, and check that `rr3-crash-*.txt` has
`REASON_CRASH_NATIVE` and a backtrace naming `libRealRacing3.so`.

## 8. Idea, not in scope: upload to CC

A "Send log to the team" action (a debug-menu entry or a CC request in the
attest answer) could POST the masked log to CC with the attest token,
stored under the member id and linked to a support case. Not designed;
CC storage limits and abuse are the open points.

## 9. Spec (decided, Tom 2026-11-17)

The spec for the patch is the body of #904; this is the same list.

1. **Where:** a new class `PrrLog` in `classes2.dex`, started by one
   guarded call at the top of `GetDeviceMacAddress()`, like attest-dex and
   updater-dex. Tool `tools/rr3_log_dex.py` v1 (`log-dex@v1`): `check` /
   `apply` / `--restore`, `dex_contents()`, a test in `tools/tests/`. No
   manifest change, no lib patch sites, no caves. Any error ends the
   thread quietly.
2. **Live log, always on:** `logcat -v threadtime --pid=<own pid>` (Java
   and native lines) into
   `Android/media/com.ea.games.r3_row/prr-log/`. Header: build tag,
   Android version, model, member id, start time.
3. **Size:** one file per session, **cut off at 2 MB** (no rotation inside
   a file; the end of a long session is in the crash report when it
   crashed). The last 3 sessions are kept (`rr3-log.txt`,
   `rr3-log.1.txt`, `rr3-log.2.txt`). Repeated lines are folded
   ("repeated N times").
4. **Masking:** the values after `Token:`, `token :`, `Authorization:`,
   `Proxy-Authorization:`, `device UID:`; IPv4 and IPv6 addresses; the
   values of `prr_secret.dat` and `prr_att.dat` and the Android id as
   literal strings. **The member id is kept.** The player doc says the
   log holds the member id and is for the team only.
5. **Crash report at the next start:** Android 11+
   `getHistoricalProcessExitReasons`; for each exit not reported yet
   (last reported time in `files/doc/prr_log.dat`): reason, description,
   the previous session's last lines (`logcat -d -b main,crash`, own uid),
   and for a native crash on Android 12+ the **raw tombstone `.pb`**.
   Android 8–10: only the crash lines still in the buffer. One
   `rr3-crash-<date>-<time>.zip` (text report + `.pb`) per crash; the last
   5 kept.
6. **Copy to `Download/RR3/`:** the crash zips only, Android 10+ through
   `MediaStore.Downloads` (no permission), at most 3 (the game deletes its
   own older copies; copies from before a reinstall stay). Copying the
   live log on request (debug menu or share) is a later step.
7. **Decoder:** `tools/rr3_tombstone.py`, Python with no outside
   packages. Prints the signal, fault address and backtrace, and names
   the patch site from `tables/lib-patch-sites.csv` for any frame inside
   one.

## 10. How long a line is kept

Nobody has measured how fast the game logs. A filtered capture in the
repo (`analysis/archive/network-test-2026-10-13.log`) averages about 150
bytes per `threadtime` line, so one 2 MB session file holds about 14,000
lines:

| Average rate | Time until the 2 MB cut-off |
|---|---|
| 2 lines/s (menus) | about 2 h |
| 10 lines/s | about 23 min |
| 50 lines/s (loading, asset downloads, OMP) | about 5 min |

So the start of a session is always kept, and the end is in the crash
report when the game crashed. What can be lost is the middle-to-end of a
long session that didn't crash: then the helper asks the player to send
the log right after the problem, or the cap is raised.

To measure: one `rr3-live.txt` capture (see
[crash-logs.md](../docs/crash-logs.md)) with a menu → race → OMP session,
then `wc -lc` it and count lines per tag. The 2 MB, 3 sessions and 5
crash reports can change once the rate is known.

## 11. Untested in this spec (phone checks, besides §7)

- When `GetDeviceMacAddress()` first runs. If it only runs after login,
  start-up lines may have left the logcat buffer before `PrrLog` starts.
- `Download/RR3/` and the deletion of the app's own older entries behave
  the same on Samsung One UI and Pixel.
- Masking covers only known patterns; a line format not listed can still
  leak something.

## 13. A debug-menu toggle (research, 2026-11-19)

Tom (2026-11-19): a debug-menu ON/OFF for the game log, ON by default.
OFF stops the live log only; crash reports stay (they cost nothing during
play). Develified lib, static analysis only.

**How entries show a value.** The menu refresh `0xe32728` switches on the
static entry index through two jump tables:
- `0x4d9566`: entries 21–314, dispatch at `0xe32974`;
- `0x4d97b2`: entries 186–296, from the shared path `0xe33060`.

A new entry would need its own case in them, which is why settings v5
reused 196 and 186. Entries whose value is a plain `.bss` byte read through
the GOT:

| Entry | Label | Byte (GOT) | Game code that reads the byte |
|---|---|---|---|
| 110 | `Time › Force Unreliable:` | `0x1fb5521` (`0x1f6e5b0`) | `0x1416b84`, `0x141732c` (game time) |
| 186 | `Crew › Disp Random Timer: ` | taken: Pin date (v5) | |
| 196 | `System › GameText Errors: ` | taken: Offline (v5) | |
| **204** | **`System › Show Info Log `** | **`0x1f83b80` (`0x1f6e5c0`)** | **`0x109fa5c` only** |
| 236, 242, 243, 245–247, 251 | Customisation entries | various | several readers each; 239–245 are in the public `trim` menu |
| 281 | `Notifications › Print (?)` | `0x1fa8548` (`0x1f6e768`) | `0x1175ef8` only |

No byte is read by its handler and the refresh alone: every one does
something in the game. 196 and 186 had their single game reader patched to
read 0, and the same is needed here.

**Recommended: entry 204, `System › Show Info Log`.**
- **What the byte does:** it gates EA's info-level logger `0x109fa18`
  (`vprintf` + `__android_log_vprint`, tag `libRealRacing3`), called from
  **911** places. The byte is 0 at start, so those lines are silent in
  normal play.
- **Handler** `0xa690cc`: flips the byte, then `b 0xe32728` (refresh).
- **Display:** `(ON)` / `(OFF)` appended to the label (strings `0x430aab`,
  `0x3d40aa`).
- **Label:** at `0x3ba009`, **21 characters** (`System|Show Info Log `).
  The new label must keep that length, e.g. `PRR|Log (restart):   `
  (shows `Log (restart):   (ON)`). `trim` keeps every `PRR|` label, so
  public builds show it.
- **Patch sites** `0x109fa5c..0x109fa64`, `0xa690cc..0xa690e4` and
  `0x3ba009`: free (`rr3_patch_sites.py find`).
- **The game reader** `0x109fa60` `ldrb w8, [x8]` → `mov w8, #0` keeps
  EA's 911 info lines off, as today.

  Not taken, but possible later: leave the reader in place, so log ON also
  turns on those 911 lines. That gives more detail but fills the 2 MB
  faster; decide once the log rate is measured.

**Why not 281:** its refresh rebuilds the visible text from the format
`Print (%s)` (`0x44170c`), so a new label wouldn't show. That would need a
second string patch.

**ON by default with a byte that starts at 0:**
- the settings file gets a flag bit, `+0x14` bit 2 = **log off**. A
  missing file or an older version has the bit clear, which means ON;
- the settings load (`0x12f1c0c` hook) sets the byte to `!bit2`;
- the handler hook goes to `toggle_saved`, as Offline's does, which saves
  `bit2 = !byte`;
- `PrrLog` (log-dex v3) reads `files/doc/debug_menu_settings.dat` itself
  at start (magic `RRDM`, version ≥ 7, `+0x14` bit 2). Off → no live log;
  crash reports still written. A change applies at the next start.

**Work, once Tom says go:**
- `rr3_debug_menu.py` settings **v7** (v6, #911, is merged), with the
  emulator test;
- log-dex v3, with its test;
- docs.

Untested: everything; the handler and refresh paths come from static
reading only.
