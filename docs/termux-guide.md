# Shizuku and Termux setup for players (summary)

A step-by-step guide for players, starting from nothing: install Shizuku,
start it and keep it working, then install Termux and let it use Shizuku
through `rish`. Other guides start from here:
[rish-guide.md](rish-guide.md) (save copy fix, crash logs) and
[getting-files.md](getting-files.md). Detailed version (why, every step
explained, phone-specific notes, troubleshooting):
[details/termux-guide-details.md](details/termux-guide-details.md) (every
detailed doc is in [`details/`](details/)). On the PRR site at
<https://site.example.org/termux> (source:
[website/termux.markdown](website/termux.markdown), with
[rish-guide.md](rish-guide.md) Parts 2–3 added).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

**Why:** on Android 11 and newer, apps can't open `Android/data`, where
the game keeps its save and data. Shizuku gives Termux the same access a
computer has over USB, without root.

**You need:** Android 11 or newer, and Wi-Fi (for starting Shizuku;
it doesn't need internet). Android 10 or older: see the details,
section 1. Have a Windows PC? [adb-guide.md](adb-guide.md) does the same
from the PC.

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

Done. Next: [rish-guide.md](rish-guide.md) to copy a save or save a crash
log.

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

More, and phone-specific notes: [details](details/termux-guide-details.md#troubleshooting).

---

Detailed version: [details/termux-guide-details.md](details/termux-guide-details.md).
Every detailed doc is in [`details/`](details/).
