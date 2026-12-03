# Game log file (`log-dex`, summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

From a build with this patch on, the game keeps its own log and writes a
crash report after it closes unexpectedly. A player finds both with a
normal file manager. No adb, Termux or Shizuku needed. Issue #904,
research in [analysis/game-log-file.md](../analysis/game-log-file.md).

`tools/rr3_log_dex.py` **v2** (`log-dex@v2`; v2 masks only the message part of each line, the same result with less work, and reads the debug menu's ON/OFF) puts the `PrrLog` class into
`classes2.dex`. It needs no new permission and doesn't change the manifest
or the lib.

## For players and helpers

| File | Where | What |
|---|---|---|
| `rr3-log.txt` | `Android/media/com.ea.games.r3_row/prr-log/` | This game session's log |
| `rr3-log.1.txt`, `rr3-log.2.txt` | same | The two sessions before |
| `rr3-crash-<date>-<time>.zip` | same; also `Download/RR3/` (Android 10+) | One per unexpected close, written when the game is next started |

**After a crash**, start the game once more (the report is written at the
start), then send the newest `Download/RR3/rr3-crash-….zip`. On Android
8–9 it's only in `Android/media/…/prr-log/`.

**For anything else** (a problem that didn't close the game), send
`rr3-log.txt` right away, before starting the game again: each start moves
the logs along by one, and the oldest is deleted.

The log holds the player's **member id**, so helpers can match it with the
server's log. Tokens, secrets, the device UID and IP addresses are
masked. Send it to the team only, not to a public channel.

### Turning it off

The log is **ON** by default. In builds with the debug menu's settings v7
([debug-menu.md](debug-menu.md)), **PRR › Log (restart)** turns it off
from the next start:
- **OFF:** no new `rr3-log.txt`, and the old logs stay as they are.
- **Crash reports** are still written (they cost nothing during play).
- **ON** again from the next start after it is switched back.

The switch is kept in `files/doc/debug_menu_settings.dat` (flags bit 2).
No file, or one from an older build, means ON.

### What the crash report says

`report.txt` in the zip starts with the **reason** Android gives:

| Reason | Means |
|---|---|
| `CRASH_NATIVE` | The game's code crashed (the lib). `tombstone.pb` holds the backtrace. |
| `CRASH` | The Java side crashed. |
| `LOW_MEMORY` | Android closed the game to free memory. Not a game bug. |
| `ANR` | The game froze and Android closed it. `anr-trace.txt` holds the threads. |
| `SIGNALED`, `EXCESSIVE_RESOURCE_USAGE`, … | Killed by the system or an app such as a task killer. |

Normal closes (by the player, an update) get no report. They're listed
once at the top of the next `rr3-log.txt` as `# earlier exit: …`.

Helpers read the backtrace with:

```bash
python3 tools/rr3_tombstone.py rr3-crash-20261118-112229.zip --report
```

It prints the signal and the backtrace like `logcat -b crash`. It also
marks every frame that lies inside one of our lib patch sites, with the
tool and patch. Check which of those patches the player's build has in
`tables/builds.csv`.

## Limits

- **Android 11+** for crash reports with a reason. On Android 8–10 the
  report holds only the crash lines still in the log buffer, if any.
- **The backtrace (`tombstone.pb`) needs Android 12+.**
- **2 MB per session.** After that the log stops, with a line saying so:
  about 2 h in menus, a few minutes of heavy loading. The game's log rate
  is not measured yet. The crash report always holds the last lines
  before a crash.
- **Offline mode** (`rr3_offline.py`) never calls the method the log
  starts from, so there is no log in offline mode.
- **Start time:** the log starts when the game first calls
  `GetDeviceMacAddress()`. Lines from before that are only kept if the
  logcat buffer still holds them.

## Making the dex

Start from the baksmali'd `classes2.dex` you would build anyway. It can
already have the signature label, `attest-dex` and `updater-dex`, but
doesn't have to:

```bash
python ~/prr/tools/rr3_log_dex.py apply out
```
```bash
java -jar smali-2.5.2.jar a out -o classes2.dex && java -jar baksmali-2.5.2.jar d -o back classes2.dex && python ~/prr/tools/rr3_log_dex.py check back
```

The check must end with `log-dex@v2` in `contents:` (e.g. `contents:
sig-label, attest-dex@v4, updater-dex@v2, log-dex@v2`). Then put
`classes2.dex` into the APK, zipalign and sign as usual. **Devel signs
every APK we hand out.** `rr3_build.py patches` reads only the lib, so a
build's `builds.csv` row names `log-dex@v2` by hand, as for attest-dex.

## Status

v1 written 2026-11-18. v2 (2026-11-19):
- masks only the message (after `TAG: `), so lines with nothing private
  skip the patterns;
- reads the debug menu's PRR › Log.

`--version 1` writes v1. Tests:
- `tools/tests/rr3_log_dex_test.py`: the dex hook, alone and with
  attest-dex and updater-dex; with `javac`, also the masking on the JVM.
- `tools/tests/rr3_tombstone_test.py`: the decoder.

`classes2-attest.dex` with attest-dex v4, updater-dex v2 and log-dex v2
assembles with smali 3.0.9 and reads back as all three.

**In no build. Not tested on a phone.** The phone checks are in #904. To
test a native crash: debug menu › `System › Test Crash - Native`, then
start the game again.

Details: [details/game-log-details.md](details/game-log-details.md).
