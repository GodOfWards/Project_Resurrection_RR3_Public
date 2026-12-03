# Game log file (`log-dex`, details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../game-log.md](../game-log.md). Tool: `tools/rr3_log_dex.py` v2
(issue #904; v1 differs only in §4's masking scope). Sources: `tools/log-dex/`
([README](../../tools/log-dex/README.md)). Decoder:
`tools/rr3_tombstone.py`. Research and the options not chosen:
[analysis/game-log-file.md](../../analysis/game-log-file.md). No lib change,
no manifest change.

## 1. The dex change

`com.firemonkeys.cloudcellapi.util.GetInfo.GetDeviceMacAddress()` gets one
guarded call at its top, before attest-dex's and updater-dex's if they're
there:

```smali
    # Project Resurrection (issue #904): the game log in a background thread
    :prr_log_try_start
    invoke-static {}, Lcom/prr/PrrLog;->start()V
    :prr_log_try_end
    .catchall {:prr_log_try_start .. :prr_log_try_end} :prr_log_catch

    :prr_log_after
    ... the method's code (and the other PRR hooks), unchanged ...

    :prr_log_catch
    goto :prr_log_after
```

The method's own code and value are unchanged. Unlike updater-dex, the
tool needs neither the signature label nor attest-dex: the method exists
in develified's `classes2.dex` too.

And `com/prr/PrrLog.smali` is copied in: one class, md5
`469f218848ac7d5c0140e29360d1912b` (`CLASS_MD5`, v2). v1's class is
`tools/log-dex/PrrLog-v1.smali`, md5 `1e9e5dcd962c04bf88a6a1b7253e70e7`
(`--version 1`).

After a smali/baksmali round trip, `check` still finds both the call and
the class (checked 2026-11-18 on `game/dex/classes2-attest.dex`).
`--restore` finds the hook only in a folder this tool patched, as with
attest-dex.

## 2. What `PrrLog` does

`start()` runs once per game start. It starts a daemon thread named
`prr-log` at the lowest priority and returns. Any error ends the thread
quietly, with one `PRR` line in logcat.

The thread:

1. **Waits** for `CC_Component.GetActivity()`, at most 120 s.
2. **Folder:** `getExternalMediaDirs()[0]/prr-log/`, which is
   `Android/media/com.ea.games.r3_row/prr-log/`. If there is none, it falls
   back to `getExternalFilesDir(null)/prr-log/` (in `Android/data`,
   reachable only with Shizuku on Android 11+).
3. **Collects the literal values to mask:**
   - the Android id;
   - `files/doc/prr_secret.dat` as lower and upper hex and as base64;
   - `files/doc/prr_att.dat` (the attest token).

   Only values of 8 characters or more are used.
4. **The ON/OFF (v2):** reads `files/doc/debug_menu_settings.dat`
   (`rr3_debug_menu.py` settings v7, PRR › Log; details in
   [debug-menu-details.md](debug-menu-details.md#the-game-log-switch-part-settings-v7-issue-904)).
   With the magic `RRDM`, at least 24 bytes and flags (`+0x14`) bit 2 set,
   the log is **OFF**: no rotation (the last logs stay), the crash reports
   of step 6 as usual, then the thread ends with one `PRR` line in logcat
   and no live log. Anything else is ON.
5. **Rotates** (ON only): `rr3-log.2.txt` is deleted, `.1` becomes `.2`, and
   `rr3-log.txt` becomes `.1` (`SESSIONS` = 3).
6. **Exit reasons** (Android 11+): see §3.
7. **Live log** (ON only): runs `logcat -v threadtime --pid=<own pid>` and reads it
   line by line:
   - a line equal to the one before (ignoring the timestamp) is counted,
     not written, then shown as `(previous line repeated N times)`;
   - the first `MemberId: N` / `MemberId=N` seen adds a line
     `# member id N`;
   - every line goes through `mask()` (§4);
   - the file is flushed whenever no more input is waiting;
   - at 2 MB (counted in characters, `CUT_OFF`) it writes
     `# cut off at 2 MB …` and stops the `logcat` process.

The header of `rr3-log.txt`:

```
# Project Resurrection game log (log-dex v2)
# pid 4300, started 2026-11-18 11:22:29 +0100
# Android 13 (SDK 33), samsung SM-A325F
# APK 107595375 bytes, installed 2026-11-16 20:01:12 +0100
# masked: tokens, secrets, device UID, IP addresses; the member id is kept
# earlier exit: 2026-11-18 11:10:02 +0100, CRASH_NATIVE (5), pid 4021, …
# crash report: rr3-crash-20261118-111002.zip
```

The APK size and date identify the build (compare with `builds.csv`).
Hashing a 100 MB APK at every start would cost too much.

## 3. Crash reports

**Android 11+:** `ActivityManager.getHistoricalProcessExitReasons(pkg, 0,
16)`. The newest exit time already seen is kept as `t=<ms>` in
`files/doc/prr_log.dat` (in the game's `doc` folder; in the log folder if
there is none). Each newer exit:
- gets a `# earlier exit:` line in the new log's header;
- gets a zip if its reason is one of 2 `SIGNALED`, 3 `LOW_MEMORY`,
  4 `CRASH`, 5 `CRASH_NATIVE`, 6 `ANR`, 7 `INITIALIZATION_FAILURE`,
  9 `EXCESSIVE_RESOURCE_USAGE` or 12 `DEPENDENCY_DIED`, and it is the
  game's main process (process name = package name);
- at most 5 zips are written per start.

`rr3-crash-<yyyyMMdd-HHmmss of the exit>.zip` holds:

| Entry | What |
|---|---|
| `report.txt` | Android, model; exit time, reason, status (the signal for 2 and 5), process, pid, importance, pss/rss, description; then `logcat -d -v threadtime -b main,system,crash --pid=<dead pid>`, last 5,000 lines, masked |
| `session-log.txt` | The last 512 KB of the `rr3-log*.txt` whose header has `# pid <dead pid>,` (v2 also looks at `rr3-log.txt`: with the log OFF nothing was rotated) |
| `tombstone.pb` | Reason 5, when Android has it (Android 12+): `getTraceInputStream()`, at most 8 MB. Top-level field 18 (`log_buffers`, the tombstone's own copy of the logcat lines, unmasked) is dropped; everything else is byte for byte. If the file doesn't parse as protobuf it is kept whole. |
| `anr-trace.txt` | Reason 6: Android's ANR trace (thread stacks), as it comes |

The zip is written as `.tmp` and renamed. Only the newest 5 are kept
(names sort by time).

**Android 8–10:** there are no exit reasons. If `logcat -d -b crash`
returns lines and the last one isn't the one noted in `prr_log.dat`
(`c=<hash>`), one zip is written, with those lines and
`session-log.txt` (the previous session).

**Copy to Downloads (Android 10+):** each new zip is inserted into
`MediaStore.Downloads` with `relative_path` `Download/RR3/`,
`mime_type` `application/zip` and `is_pending` 1 while writing, then 0.
Afterwards the game's own entries in `Download/RR3/` named `rr3-crash-%`
are listed newest first, and all but 3 are deleted. Android lists only the
files the app owns, so copies from before a reinstall are left alone. No
permission is needed on Android 10+.

## 4. Masking

**v2: only the message is checked.** In a threadtime line
(`MM-DD HH:MM:SS.mmm  PID  TID L TAG     : message`, recognised by
`messageStart()`: digits and separators at fixed places, pid, tid, a level
letter `VDIWEFA`, then the first `: `), the date, time, ids, level and tag
are kept as they are and only the message goes through the steps below.
A line that doesn't have that shape (headers, `--------- beginning of
main`) is checked whole. When the message has no `:`, `=` or `.`, steps
2–6 are skipped. In v1 the prefix's time always held `:` and `.`, so every
line ran every pattern. A line with nothing to mask comes back unchanged,
with no copy made.

`mask(line)`, in this order:

1. The literal values from step 3 of §2 → `***`.
2. `Authorization:` / `Proxy-Authorization:` → the rest of the line is
   `***`.
3. The value after `token`, `secret`, `password`, `passwd`, `x-prr-att`,
   `x-prr-sig` followed by `:` or `=` (also in JSON `"secret":"…"` and URLs
   `?token=…&`) → `***`. The value ends at a space, `]`, `,`, `;`, a
   quote, `)`, `}` or `&`. This covers the lib's `[Token: %s]`,
   `Token: %s` and `Firebase auth token : %s`.
4. `device UID: <value>` → `***`.
5. IPv4 addresses → `x.x.x.x`. A four-part version number such as
   `1.2.3.4` is masked too; three-part ones like `14.0.1` are kept.
6. IPv6 addresses (a group with `::` or a hex letter, at least 3 groups) →
   `x:x:x:x`. MAC addresses look the same and are masked too. Times such
   as `22:43:30` are kept.

**Kept:** the member id (`[MemberId: N]`). Masking covers known patterns
only: a line in a format not listed here can still carry something
private. `tools/tests/log-dex/com/prr/PrrLogCheck.java` holds the cases
checked.

## 5. `rr3_tombstone.py`

It reads `tombstone.pb`, or the zip. The field numbers are from AOSP's
`tombstone.proto`:

| Message | Fields used |
|---|---|
| `Tombstone` | arch 1, build_fingerprint 2, timestamp 4, pid 5, tid 6, uid 7, command_line 9, signal_info 10, abort_message 14, causes 15, threads 16 (map uint32 → Thread), log_buffers 18 (only counted), process_uptime 20 |
| `Signal` | number 1, name 2, code 3 (int32: `SI_TKILL` is −6), code_name 4, has_fault_address 8, fault_address 9 |
| `Thread` | id 1, name 2, current_backtrace 4, backtrace_note 7 |
| `BacktraceFrame` | rel_pc 1, pc 2, function_name 4, function_offset 5, file_name 6, file_map_offset 7, build_id 8 |
| `Cause` | human_readable 1 |

It prints the crashing thread first (`--all-threads` adds the rest). For
a frame whose file name contains `libRealRacing3.so`, `rel_pc` is the
lib's own address (the same numbers as in `tables/lib-patch-sites.csv`,
[crash-logs-details.md](crash-logs-details.md)). Every row with
`start <= rel_pc < end` is listed under the frame as
`<- PATCH SITE: tool (patches)`.

The table holds every variant of every tool, so a hit means "one of
these, if the build has it".

**Not checked against a real tombstone yet.** The test encodes made-up
tombstones with these field numbers.

## 6. Test

`tools/tests/rr3_log_dex_test.py`:
- the shipped class: version, one class, names, the 2 MB cut-off, the
  Android calls, the SDK 29 and 30 checks;
- the hook on a plain method and on the label with attest-dex v4 and
  updater-dex v1: order, restore of each tool with the others in place,
  apply twice, a changed class;
- with `javac`: `PrrLogCheck` runs the masking, folding key, reason names
  and `dropField` on the JVM.

`tools/tests/rr3_tombstone_test.py`: the decoder on made-up tombstones
and zips.

Checked by hand on 2026-11-18, not part of the tests:
- D8 8.7.18 + baksmali 3.0.9 rebuild updater-dex's `PrrUpdate.smali` byte
  for byte, so the same tools made `PrrLog.smali`;
- `classes2-attest.dex` with attest-dex v4 + updater-dex v1 + log-dex v1
  assembles with smali 3.0.9, and baksmali reads back all three hooks in
  that order (log, update, attest).

## 7. Phone checks (#904)

1. An app targeting SDK 36 can still run `logcat` and read its own lines
   on Android 13–16, without `READ_LOGS` or the log-access dialog.
2. At the next start, `logcat --pid=<dead pid>` returns the previous
   process's lines.
3. The `-b crash` lines are readable by the app.
4. `getTraceInputStream()` gives the tombstone on the A15 and A32, and
   `rr3_tombstone.py` reads it (the first real file checks the field
   numbers).
5. Some brands (MIUI/HyperOS, Huawei) limit app logging.
6. Release builds really print the private format strings that masking
   targets.
7. `Android/media/com.ea.games.r3_row/` shows in Samsung My Files and
   Files by Google on Android 14+.
8. When `GetDeviceMacAddress()` first runs.
9. `Download/RR3/` and the deletion of the app's own older entries behave
   the same on Samsung and Pixel.
10. Crashlytics (in the APK; its EA project is dead) doesn't get in the
    way.
