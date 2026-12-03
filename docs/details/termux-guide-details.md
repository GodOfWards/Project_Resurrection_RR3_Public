# Shizuku and Termux setup for players (detailed)

Every step of [termux-guide.md](../termux-guide.md), with why it's needed,
what to expect, phone-specific notes and troubleshooting. The other player
guides ([rish-guide](rish-guide-details.md),
[getting-files](getting-files-details.md)) start from the setup here.
Will also be on the PRR site at <https://site.example.org/termux>.

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

## 0. Status

| What | Status |
|---|---|
| Shizuku pairing and start via Wireless debugging, `rish` export, `./rish -c id` → `uid=2000(shell)` | Confirmed on Tom's phone (Samsung Galaxy A32), used by the team since 2026-10 (rish-guide, #59). No brand-specific Shizuku problem on record (sessions and docs checked 2026-11-17) |
| Termux and Shizuku from the Play Store | The versions players are told to use (Tom, 2026-11-17). The `rish` steps are the same for any Termux: the package is `com.termux` either way |
| "Disable adb authorization timeout", battery **Unrestricted** | Untested whether needed; harmless |
| Xiaomi "USB debugging (Security settings)" | Untested here |
| Shizuku keeps running with Wireless debugging off, until reboot | Untested on every phone |
| Phone-specific notes (section 8) | All untested: general advice, no player report behind them yet |

## 1. What it is and why

- **Shizuku** starts a small helper with the rights of Android's `shell`
  user (uid `2000`), the same rights a computer gets over USB debugging.
  Apps that support it (Termux through `rish`, some file managers) can
  then ask that helper to do things for them.
- **Why players need it:** on Android 11 and newer, apps can't read or
  write `Android/data/<app>`, where Real Racing 3 keeps its save
  (`files/doc/character.2.dat`), its login key (`files/doc/prr_secret.dat`)
  and its game data. The `shell` user can.
- **`rish`** is Shizuku's shell for terminal apps: `./rish -c '<command>'`
  runs one command as `shell`.
- **Android 10 and older** don't block `Android/data`: a normal file
  manager works, Shizuku isn't needed. Shizuku can still be started
  there, but only with a computer (`adb`: [adb-guide.md](../adb-guide.md)
  Part 8) or root, not Wireless debugging (Android 11+).
- **Rooted phones** can start Shizuku with root (Shizuku's **Start** under
  *Start (for rooted devices)*), or use `su -c` in place of `./rish -c` in
  every guide.

## 2. Install Shizuku

1. Install **Shizuku** from the Play Store (package
   `moe.shizuku.privileged.api`).
2. Open it. On Android 13 and newer, allow notifications: the pairing
   code is typed into a Shizuku notification, so without this permission
   there is nowhere to type it.

## 3. Developer options and Wireless debugging

1. Settings → About phone → tap **Build number** 7 times, until it says
   you are a developer. Where it is on some phones:

   | Phone | Tap 7 times |
   |---|---|
   | Most (Pixel, Motorola, Nothing, …) | About phone → **Build number** |
   | Samsung | About phone → Software information → **Build number** |
   | Xiaomi / Redmi / POCO (HyperOS, MIUI) | About phone → **OS version** (HyperOS) or **MIUI version** |
   | Oppo / Realme / OnePlus (ColorOS) | About device → Version → **Build number** |

2. **Developer options** is now in Settings → System (Samsung and Xiaomi:
   at the bottom of Settings, or Additional settings on Xiaomi).
3. **Connect to a Wi-Fi network.** Wireless debugging only turns on while
   connected to Wi-Fi. The network needn't have internet: another
   phone's hotspot works (untested here).
4. Turn on **Wireless debugging** and confirm "Allow wireless debugging on
   this network".

## 4. Pair (once)

1. In Shizuku, under *Start via Wireless debugging*, tap **Pairing**.
   Shizuku shows a notification saying it's looking for the pairing
   service.
2. Open Developer options → **Wireless debugging** → **Pair device with
   pairing code**. A 6-digit code and an address appear. Leave this
   screen open.
3. Pull down the notification bar. Shizuku's notification now offers to
   **enter the pairing code**: tap it, type the 6 digits, send.
4. Shizuku's notification says pairing succeeded, and Wireless debugging
   lists Shizuku under *Paired devices*.

If closing the code dialog makes it vanish before you can type the code,
open Shizuku and Settings side by side (split screen) and try again.

Pairing is kept until you remove it under *Paired devices*, reset
Developer options, or reset the phone.

## 5. Start, and keep it working

1. In Shizuku tap **Start** (under *Start via Wireless debugging*). After
   a few seconds the top card reads **Shizuku is running** with a
   version.
2. **After every reboot** Shizuku is stopped. Connect to Wi-Fi, turn on
   Wireless debugging, tap **Start**. No new pairing.
3. Once running, Shizuku's helper keeps running when Wireless debugging or
   Wi-Fi is turned off, until the next reboot (untested on every phone).
   Some phones may stop it when memory runs low; then just start it again.
4. Optional, to avoid surprises:
   - Developer options → **Disable adb authorization timeout** (Android
     11+). Android otherwise forgets debugging authorizations not used for
     7 days, which can mean pairing again.
   - Settings → Apps → Shizuku → Battery → **Unrestricted** (wording
     varies: "Don't optimise", "No restrictions").
   - Don't turn off Developer options as a whole: that stops Shizuku, and
     on some phones removes the pairing.
5. Some newer Shizuku versions offer starting by themselves after a reboot
   without root. If your Shizuku shows such a setting, it is optional;
   untested here.

## 6. Install Termux

1. Install **Termux** from the Play Store (package `com.termux`).
   - Termux from F-Droid or GitHub is signed with another key. Android
     won't install the Play Store one over it ("App not installed" or a
     package conflict). Either keep the one you have, or uninstall it
     first. Uninstalling deletes Termux's home folder (`~`), so `rish`
     has to be copied again (section 7).
   - Termux add-ons (Termux:API and others) must come from the same place
     as Termux itself. None are needed here.
2. Open Termux and wait for the first setup to finish (a `$` prompt).
3. Give it access to shared storage:
   ```sh
   termux-setup-storage
   ```
   Accept the Android prompt. Afterwards `~/storage/downloads` is your
   `Download` folder. If the prompt never appears, give Termux the
   storage ("Files and media" / "All files") permission in Settings →
   Apps → Termux → Permissions, and run the command again.

## 7. Connect Termux to Shizuku (`rish`)

1. **Export.** In Shizuku: **Use Shizuku in terminal apps** → **Export
   files**. Pick `Download`, create a folder `shizuku`, and select it.
   This writes `rish` and `rish_shizuku.dex` there.
2. **Copy into Termux's home** (programs can't run from shared storage):
   ```sh
   cp ~/storage/downloads/shizuku/rish ~/storage/downloads/shizuku/rish_shizuku.dex ~/
   ```
3. **Prepare:**
   ```sh
   cd ~ && sed -i 's/PKG/com.termux/' rish && chmod 700 rish && chmod 400 rish_shizuku.dex
   ```

   | Part | What it does |
   |---|---|
   | `sed -i 's/PKG/com.termux/' rish` | The exported `rish` has the placeholder `PKG` where the terminal app's package name goes; this fills in Termux's |
   | `chmod 700 rish` | Makes it runnable |
   | `chmod 400 rish_shizuku.dex` | Read-only; Android 14+ refuses to load a writable `.dex` |

4. **Authorize and test:**
   ```sh
   ./rish -c id
   ```
   The first time, Shizuku asks whether Termux may use it: tap **Allow all
   the time**. Expected output: `uid=2000(shell) gid=2000(shell)
   groups=...`. Termux is now on Shizuku's list of authorized
   applications (Shizuku main screen), where it can be turned off or on.
5. **Check the game folder** (game installed):
   ```sh
   ./rish -c 'ls /sdcard/Android/data/com.ea.games.r3_row/files'
   ```
   A list with `doc` in it: done.

Rules for using `rish` (all guides):

- Run it as `./rish` from `~` (Termux's home, where Termux starts).
- **Paste one line at a time.** Text pasted after a `./rish` line can be
  swallowed as its input and never run.
- `rish` can't see Termux's home folder; pass files through
  `/sdcard/Download/`.
- After an update of Shizuku, export and copy `rish` again (steps 1–3) if
  `./rish` stops working (the files must match the Shizuku version;
  untested).

## 8. Phone-specific notes

| Phone | Note | Status |
|---|---|---|
| Xiaomi / Redmi / POCO (HyperOS, MIUI) | Developer options → also turn on **USB debugging (Security settings)** if Start fails or commands are refused. Needs a Mi account and a SIM on some models | Untested here |
| Samsung (One UI) | Apps can be put to sleep: Settings → Battery → Background usage limits → make sure Shizuku isn't under *Sleeping* / *Deep sleeping* apps | Untested here |
| Any phone with an aggressive battery saver | Set Shizuku's battery use to **Unrestricted** | Untested whether needed |

## Troubleshooting

| What you see | Cause | Do this |
|---|---|---|
| No Shizuku notification after tapping **Pairing** | Notifications blocked | Settings → Apps → Shizuku → Notifications on; tap **Pairing** again |
| The code dialog closes when you pull down notifications | Some phones close it | Split screen: Shizuku and Settings side by side |
| "Pairing failed" / wrong code | The code changes each time the dialog opens | Open **Pair device with pairing code** again, use the new code |
| Wireless debugging won't turn on | Not on Wi-Fi | Connect to Wi-Fi (any network, internet not needed) |
| **Start** does nothing or fails | Wireless debugging off, or the port changed | Turn Wireless debugging off and on, then **Start** |
| Shizuku not running after a while | Reboot, or the phone stopped it | **Start** again (section 5); battery **Unrestricted** |
| `./rish -c id` hangs, or "not authorized" | Shizuku not running, or Termux denied | Start Shizuku. Shizuku → authorized applications → Termux on |
| `./rish: No such file or directory` | Not in `~`, or the copy failed | `cd ~`, then section 7 steps 2–3 |
| `./rish: Permission denied` | `chmod` step skipped | Section 7 step 3 |
| An error about the `.dex` being writable | `chmod 400` skipped (Android 14+) | Section 7 step 3 |
| `cp: … No such file or directory` (section 7 step 2) | Exported elsewhere, or `termux-setup-storage` not done | Section 6 step 3, then section 7 step 1 again |
| Pasted lines never ran | Swallowed after a `./rish` line | One line at a time |
| Play Store Termux won't install | Another Termux (F-Droid/GitHub) is installed | Section 6 step 1 |
| `ls` of the game folder: `No such file or directory` | Game not installed, or never opened | Open the game once, close it, run it again |

---

Summary: [termux-guide.md](../termux-guide.md). Every detailed doc is in
[`details/`](.).
