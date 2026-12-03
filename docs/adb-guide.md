# ADB from a Windows PC for players (summary)

A step-by-step guide for players with a Windows PC: set up a work folder
`C:\RR3` with Google's ADB, connect the phone by USB, then install the
game, back up and restore your save and login key, save a crash log, or
start Shizuku. Detailed version (why, every step explained, more
failures): [details/adb-guide-details.md](details/adb-guide-details.md)
(every detailed doc is in [`details/`](details/)). For the PRR site at
`/adb` (source: [website/adb.markdown](website/adb.markdown)).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

**You need:** a Windows 10 or 11 PC, a USB cable that carries data (not
charge-only), and the phone. No phone app needed. Without a PC, use
Shizuku and Termux on the phone instead: [termux-guide.md](termux-guide.md).

**How to type the commands:** open **PowerShell** (Start menu → type
`PowerShell` → Windows PowerShell). Paste **one line at a time** and press
Enter, wait for it to finish, then the next.

The work folder:

| Folder | What goes in it |
|---|---|
| `C:\RR3\platform-tools` | `adb.exe` (Google's Platform Tools) |
| `C:\RR3\apk` | the game APK |
| `C:\RR3\backup` | copies of your `files/doc` (save and login key) |
| `C:\RR3\logs` | crash logs |

## Part 1. Work folder and ADB (once)

1. Make the folders:
   ```powershell
   New-Item -ItemType Directory -Force C:\RR3\apk, C:\RR3\backup, C:\RR3\logs
   ```
2. Go into it:
   ```powershell
   cd C:\RR3
   ```
3. Speed up downloads (PowerShell's progress bar slows them a lot):
   ```powershell
   $ProgressPreference = 'SilentlyContinue'
   ```
   Then download Google's Platform Tools:
   ```powershell
   Invoke-WebRequest https://dl.google.com/android/repository/platform-tools-latest-windows.zip -OutFile platform-tools.zip
   ```
4. Unpack it (makes `C:\RR3\platform-tools`):
   ```powershell
   Expand-Archive platform-tools.zip -DestinationPath C:\RR3 -Force
   ```
5. Check:
   ```powershell
   .\platform-tools\adb.exe version
   ```
   It prints `Android Debug Bridge version …`.

**Every time you open PowerShell** for this guide, run these two lines
first, so `adb` works from `C:\RR3`:
```powershell
cd C:\RR3
```
```powershell
Set-Alias adb C:\RR3\platform-tools\adb.exe
```

## Part 2. Connect the phone (once per PC)

1. On the phone: Settings → About phone → tap **Build number** 7 times
   (Xiaomi: **OS version**; Samsung: Software information → **Build
   number**). Then Settings → System → **Developer options** → turn on
   **USB debugging**.
2. Plug the phone into the PC. If the phone asks what the USB connection
   is for, pick **File transfer**.
3. On the PC:
   ```powershell
   adb devices
   ```
4. The phone shows **Allow USB debugging?** Tick **Always allow from this
   computer** and tap **Allow**. Run `adb devices` again: the line must end
   in `device`.

`unauthorized`: the prompt wasn't accepted, unplug and plug in again.
Nothing listed: see [When it doesn't work](#when-it-doesnt-work).
**Don't post the `adb devices` output in public:** the code it shows is
your phone's serial number.

## Part 3. Install or update the game

1. Download the current APK (b62) into `apk`:
   ```powershell
   Invoke-WebRequest https://rr3-apk.example.org/rr3-b62.apk -OutFile apk\rr3-b62.apk
   ```
2. Check it:
   ```powershell
   (Get-FileHash -Algorithm MD5 apk\rr3-b62.apk).Hash
   ```
   b62: `9199128FB2220EC3F4F1162DDEA0D16C`. Different: download again.
3. Install it over the game you have (keeps your data):
   ```powershell
   adb install -r apk\rr3-b62.apk
   ```
   `Success` means done. The phone may show Play Protect: allow it.
4. `INSTALL_FAILED_UPDATE_INCOMPATIBLE`: the installed game has another
   signature (for example the original `develified.apk`). **Don't
   uninstall yet.** Back up first (Part 4), then:
   ```powershell
   adb uninstall com.ea.games.r3_row
   ```
   ```powershell
   adb install apk\rr3-b62.apk
   ```
   Turn on **airplane mode**, open the game once (it creates its
   folders), close it, restore your backup (Part 5), then turn airplane
   mode off. Opening it online first would make a new login key before
   your old one is back (`CCDI0`). A backup only brings your login back if
   it was made on one of our builds. The game downloads its data again by
   itself. (Airplane-mode first start: untested.)

Newer builds: the link is on <https://site.example.org/update>; change the
file name and md5 to the new build's.

## Part 4. Back up your save and login key

1. Close the game:
   ```powershell
   adb shell am force-stop com.ea.games.r3_row
   ```
2. Copy `files/doc` into a dated folder:
   ```powershell
   adb pull /sdcard/Android/data/com.ea.games.r3_row/files/doc "backup\doc-$(Get-Date -Format yyyy-MM-dd)"
   ```
3. Check the sizes:
   ```powershell
   Get-ChildItem backup -Recurse | Select-Object FullName, Length
   ```
   `character.2.dat` (your save) is about 4 MB; `prr_secret.dat` (your
   login key) is there and not 0. `Permission denied` or a 0-byte file:
   Part 6.

**Never share `prr_secret.dat` or the backup folder:** anyone with that
file can log in as you.

## Part 5. Restore a backup

Use this after a reinstall, or to put a save back. The game must have been
opened once since it was installed (after a reinstall: in airplane mode,
Part 3 step 4), then closed.

1. Close the game:
   ```powershell
   adb shell am force-stop com.ea.games.r3_row
   ```
2. Copy the backup to the phone's `Download` (change the date to your
   backup's):
   ```powershell
   adb push backup\doc-2026-11-17 /sdcard/Download/rr3-doc
   ```
3. Copy it into the game's existing `doc` folder (never delete or replace
   the folder itself):
   ```powershell
   adb shell 'cp /sdcard/Download/rr3-doc/* /sdcard/Android/data/com.ea.games.r3_row/files/doc/'
   ```
4. Remove the copy in `Download` (it holds your login key):
   ```powershell
   adb shell rm -r /sdcard/Download/rr3-doc
   ```
5. Run the check in Part 6 step 1, then open the game.

Pushing straight into `Android/data` can fail with `remote fchown()
failed`; that's why it goes through `Download`. The restore over ADB is
untested as written; it is the same copy the Termux guide does.

## Part 6. `Permission denied` or 0-byte copies

After a restore that recreated `files/doc` (with a file manager or a data
zip), new saves can become unreadable for ADB. Check and fix the folder.

1. Check:
   ```powershell
   adb shell ls -ln /sdcard/Android/data/com.ea.games.r3_row/files
   ```
   The `doc` line should show `drwxrws` and `1078` (fourth column).
   `2000 2000`, or no `s`: fix it.
2. Fix:
   ```powershell
   adb shell 'chgrp 1078 /sdcard/Android/data/com.ea.games.r3_row/files/doc && chmod 2770 /sdcard/Android/data/com.ea.games.r3_row/files/doc'
   ```
   No output means it worked.
3. Open the game, play a race, close it. Saves from now on can be copied.

Why this happens: [rish-guide.md](rish-guide.md#part-2-save-copies-are-0-bytes--permission-denied)
(ADB runs as the same `shell` user as `rish`).

## Part 7. Save a crash log

1. **Right after the game closes** (before rebooting the phone):
   ```powershell
   cmd /c "C:\RR3\platform-tools\adb.exe logcat -b crash -d > C:\RR3\logs\rr3-crash.txt"
   ```
2. Check it has the game in it:
   ```powershell
   (Select-String r3_row logs\rr3-crash.txt).Count
   ```
   More than `0`: the log is `C:\RR3\logs\rr3-crash.txt`. `0`: it wasn't a
   crash the phone recorded; go to step 3.
3. **Record while playing:** clear the old log, then start recording:
   ```powershell
   adb logcat -c
   ```
   ```powershell
   cmd /c "C:\RR3\platform-tools\adb.exe logcat -b main,system,events,crash -v time > C:\RR3\logs\rr3-live.txt"
   ```
   Keep the phone plugged in, play until the game closes, then press
   **Ctrl+C** in PowerShell soon after. It records the whole phone and
   keeps growing while it runs (it can reach hundreds of MB), so don't
   leave it running. Pack it:
   ```powershell
   Compress-Archive logs\rr3-live.txt logs\rr3-live.zip -Force
   ```

Send logs to the team **only when they ask, and only in private**. On
b61 and later, the game's own crash report (`Download/RR3/rr3-crash-….zip`)
usually says enough ([game-log.md](game-log.md)).

## Part 8. Start Shizuku from the PC

For phones where Wireless debugging doesn't work (Android 10 and older, or
no Wi-Fi). Install Shizuku from the Play Store and open it. Under *Start by
connecting to a computer*, tap **View command**: it shows one `adb shell
…` line. Type that line in PowerShell (after the two setup lines). Shizuku
then says **Shizuku is running**. Continue with
[termux-guide.md](termux-guide.md) Part 3. Like the Wireless debugging
start, this is needed again after every reboot.

## When it doesn't work

| What you see | Do this |
|---|---|
| `adb devices` lists nothing | Another cable (charge-only cables don't work) or USB port; pick **File transfer** on the phone; USB debugging on? Then the phone maker's USB driver (details, section 3) |
| `unauthorized` | Unplug, plug in, accept **Allow USB debugging**. No prompt: Developer options → **Revoke USB debugging authorizations**, then plug in again |
| `adb : The term 'adb' is not recognized` | Run the two setup lines (`cd C:\RR3`, `Set-Alias …`) |
| `more than one device/emulator` | Unplug other phones; close Android emulators |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | Another signature installed: Part 3 step 4 |
| `INSTALL_FAILED_USER_RESTRICTED` (Xiaomi) | Developer options → **Install via USB** on (details, section 4) |
| `INSTALL_FAILED_INSUFFICIENT_STORAGE` | Free up space on the phone |
| `INSTALL_FAILED_VERSION_DOWNGRADE` | The APK is older than the installed game: get the current one |
| `adb: error: cannot stat '…': No such file or directory` | You're not in `C:\RR3`, or the file has another name (a second download is saved as `name (1).apk`). `cd C:\RR3`, check the name with `dir apk` |
| `remote fchown() failed` on `adb push` | Push to `/sdcard/Download/` first, then `adb shell cp` (Part 5) |
| `Permission denied` / 0-byte file on `adb pull` | Part 6. Still denied: tell the team your phone model (some phones, e.g. a Galaxy A15, don't let ADB read files the game wrote) |
| `CCDI0` after reinstalling | Your login key changed. Restore `files/doc` (Part 5), or on b57 or newer force-stop and reopen; see [Known issues](known-issues-players.md) |

---

Detailed version: [details/adb-guide-details.md](details/adb-guide-details.md).
Every detailed doc is in [`details/`](details/).
