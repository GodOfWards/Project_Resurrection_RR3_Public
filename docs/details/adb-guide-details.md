# ADB from a Windows PC for players (detailed)

Every step of [adb-guide.md](../adb-guide.md), with why it's needed, what
to expect, and more failures. Windows 10/11 and PowerShell only for now.

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

## 0. Status

| What | Status |
|---|---|
| `adb install -r`, `adb pull`, `adb shell` against the game | Used by the team on Windows (`docs/build-pc.md`, `docs/details/splash-logo-details.md`) |
| `remote fchown() failed` when pushing into `Android/data` | Confirmed on a Galaxy A15 from PowerShell (2026-11-08, `.depot`); pushing to `Download` and `adb shell cp` worked (`docs/splash-logo.md`, `analysis/splash-screen.md`) |
| ADB can't read files the game wrote (`Permission denied`) | Seen on the same A15 for `.depot` files (2026-11-08). Whether `files/doc` is affected there when its group is right: untested |
| `cannot stat` on `adb push` | Seen by Tom: wrong folder, or the file saved as `name (1).ext` |
| The whole guide as written (folder `C:\RR3`, `Set-Alias`, `cmd /c` logcat, the restore in Part 5, the airplane-mode first start) | Untested as a whole: written 2026-11-17 |
| Starting Shizuku from the PC | The command comes from Shizuku itself; untested here |

## 1. What ADB is and why

- **ADB** (Android Debug Bridge) is Google's tool for talking to a phone
  from a PC. Commands run on the phone as the `shell` user (uid `2000`),
  the same user Shizuku's `rish` uses
  ([termux-guide-details.md](termux-guide-details.md) section 1). So the
  same rules apply: it can read and write `Android/data` on Android 11+,
  where normal apps and file managers can't.
- **Why a work folder:** one place for the tool, the APK, backups and
  logs; no installer, nothing added to Windows' settings or PATH. `C:\RR3`
  has no spaces, so the commands need no extra quotes. Delete the folder
  to remove everything.
- **Why PowerShell:** it comes with Windows 10/11 and can download and
  unzip without extra programs.
- **Android 10 and older:** ADB works the same; `Android/data` is also
  open to file managers there.

## 2. Platform Tools

- The zip comes from Google: `dl.google.com/android/repository/platform-tools-latest-windows.zip`
  (the link Google's Platform Tools page gives). It unpacks into a
  `platform-tools` folder holding `adb.exe` and its two DLLs.
- `Set-Alias adb C:\RR3\platform-tools\adb.exe` lasts until that
  PowerShell window closes, so it is repeated each time. It changes
  nothing permanently.
- Running `adb.exe` isn't blocked by PowerShell's script policy (that only
  applies to `.ps1` scripts).
- Already have ADB elsewhere (Android Studio, an older Platform Tools)?
  Fine, but use one: two different ADB versions fight over the connection
  ("adb server version doesn't match"). Close the other with
  `adb kill-server`.

## 3. USB connection and drivers

1. Developer options appear after 7 taps on the build number. Where it
   is:

   | Phone | Tap 7 times |
   |---|---|
   | Most (Pixel, Motorola, Nothing, …) | About phone → **Build number** |
   | Samsung | About phone → Software information → **Build number** |
   | Xiaomi / Redmi / POCO | About phone → **OS version** (HyperOS) or **MIUI version** |
   | Oppo / Realme / OnePlus | About device → Version → **Build number** |

2. **USB debugging** in Developer options. On Xiaomi also see section 4.
3. The first `adb devices` starts ADB's background server
   (`daemon started successfully`) and makes the phone ask **Allow USB
   debugging?** with the PC's key fingerprint. **Always allow from this
   computer** saves it.
4. `adb devices` shows a serial and a state:

   | State | Meaning |
   |---|---|
   | `device` | Ready |
   | `unauthorized` | The prompt wasn't accepted; unplug and plug in, or revoke authorizations (Developer options) and retry |
   | `offline` | Unplug, `adb kill-server`, plug in |
   | nothing | Cable, port, USB mode or driver |

   The serial identifies the phone: don't post it in public.
5. **Drivers:** Windows 10/11 recognise most phones for ADB by
   themselves. If `adb devices` lists nothing and Device Manager shows an
   unknown "ADB Interface" or a yellow mark: Pixel / Nexus need Google's
   USB Driver; Samsung, Xiaomi and others publish their own USB driver on
   their sites. Untested here which phones need it.
6. **Wireless instead of a cable** (Android 11+, same Wi-Fi): Developer
   options → Wireless debugging → **Pair device with pairing code**, then
   `adb pair <ip>:<port>` with the code, then `adb connect <ip>:<port>`
   (the port on the main Wireless debugging screen, not the pairing one).
   Untested here; the cable is simpler.

## 4. Installing the APK

- `adb install -r` installs over the existing app and keeps its data
  (`-r` = replace). It only works when the APK has the **same signature**
  as the installed game. Every Project Resurrection build is signed by
  devel with the same key, so later builds update normally
  ([installing.md](../installing.md)).
- **`INSTALL_FAILED_UPDATE_INCOMPATIBLE`:** the installed game is signed
  with another key (the original `develified.apk`, or an own-key build).
  Uninstalling deletes `Android/data/com.ea.games.r3_row`, so back up
  first. Never re-sign our APK to get around this: other keys are refused
  by our server and make you a new player
  ([installing.md](../installing.md)).
- **The first start after a reinstall:** the game makes a new login key
  (`files/doc/prr_secret.dat`) if none is there. If it goes online with
  it, the server may refuse the phone (`CCDI0`) or, on b57, swap to the new
  key; putting the old key back afterwards would then mismatch. Starting
  once in airplane mode makes the folders without talking to the server;
  the restored old key is then used at the next (online) start. Only a
  key from one of our builds is known to the server: a backup made on the
  original `develified.apk` doesn't bring a login back. Untested;
  the safe order otherwise is the helpers' guide's "put `prr_secret.dat`
  back before you start the game again".
- **Xiaomi / Redmi / POCO:** `INSTALL_FAILED_USER_RESTRICTED` means
  Developer options → **Install via USB** is off. Turning it on can need a
  Mi account and a SIM card. Also **USB debugging (Security settings)**
  for `adb shell` commands that change things. Untested here.
- **Play Protect** may ask to scan the app, or warn it's from an unknown
  developer: allow or **Install anyway**.
- **`INSTALL_FAILED_VERSION_DOWNGRADE`:** Android refuses an APK with a
  lower version code than the installed one.
- The md5 check catches a broken download. b57's is in
  `tables/builds.csv` (`apk_md5`).

## 5. Backup and restore

- `adb pull <phone folder> <PC folder>` copies a folder; when the PC
  folder doesn't exist yet, it becomes the copy (so `backup\doc-<date>`
  holds the files directly).
- A full backup (all game data, several GB) works the same way with
  `/sdcard/Android/data/com.ea.games.r3_row`. Not needed for b57, which
  downloads its data again by itself.
- **Restore through `Download`:** `adb push` straight into
  `Android/data/...` can fail with `remote fchown() failed` (seen by the
  team). Pushing to `Download` and copying with `adb shell cp` works.
- **Copy into the existing `doc` folder; never replace it.** The game's
  folder has group `1078` and the setgid bit, so new files stay readable
  for ADB and Shizuku. A folder recreated by ADB, a file manager or a zip
  loses that, and every later save is unreadable from outside
  ([rish-guide-details.md](rish-guide-details.md) section 1). Part 6 of
  the guide fixes it.
- `adb shell '…'`: PowerShell passes the single-quoted text as one piece,
  and the phone's shell runs it (including `*` and `&&`).

## 6. Crash logs

- **Why `cmd /c`:** in Windows PowerShell 5, `>` writes UTF-16 text,
  which doubles the size and confuses some readers. `cmd`'s `>` keeps
  logcat's bytes as they are. The alias doesn't exist inside `cmd`, hence
  the full path.
- `logcat -b crash -d` prints the phone's crash buffer and exits. It's
  kept until reboot, but some phones keep only minutes of the other
  buffers, so save logs right away. Empty or no `r3_row`: Android killed the game (often
  memory) rather than a native crash; record a live log.
- The live log runs until **Ctrl+C**. `logcat -c` first clears old lines,
  so the file holds only this session. Reading logs:
  [crash-logs.md](../crash-logs.md).

## 7. Shizuku from the PC

Shizuku shows the exact command under *Start by connecting to a
computer* → **View command** (it depends on the Shizuku version, so the
guide doesn't print one). It is needed again after every reboot. Then
continue with [termux-guide.md](../termux-guide.md) Part 3.

## Troubleshooting

| What you see | Cause | Do this |
|---|---|---|
| `Invoke-WebRequest` very slow | PowerShell 5's progress bar | Run `$ProgressPreference = 'SilentlyContinue'` first, then download again |
| `Expand-Archive`: file exists | Unpacked before | `-Force` (already in the command) |
| `adb` not recognized | New PowerShell window | The two setup lines |
| `adb server version (…) doesn't match this client` | Another ADB running | `adb kill-server`, then use only `C:\RR3`'s |
| `no devices/emulators found` | Not connected | Section 3 |
| `unauthorized` / `offline` | Prompt / connection | Section 3 step 4 |
| `more than one device/emulator` | Two phones or an emulator | Unplug or close; or add `-s <serial>` after `adb` |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | Other signature | Section 4 |
| `INSTALL_FAILED_USER_RESTRICTED` | Xiaomi Install via USB | Section 4 |
| `INSTALL_FAILED_INSUFFICIENT_STORAGE` | Phone full | Free space |
| `remote fchown() failed` | Push into `Android/data` | Through `Download` (section 5) |
| `Permission denied` / 0-byte pull | `doc` folder lost group `1078`; on some phones (A15) app-owned files | Guide Part 6; else report the phone model |
| `cannot stat '…'` on push | Wrong folder or file name (`name (1).ext`) | `cd C:\RR3`; `dir` |
| `INSTALL_FAILED_VERSION_DOWNGRADE` | Older APK than installed | Use the current build |
| `adb: error: … No such file or directory` on pull | Game never opened, or wrong path | Open the game once; check the path |
| `CCDI0` after a reinstall | New login key | Section 4; helpers-guide.md 2b |

---

Summary: [adb-guide.md](../adb-guide.md). Every detailed doc is in
[`details/`](.).
