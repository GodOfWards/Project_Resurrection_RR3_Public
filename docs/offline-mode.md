# Offline mode and Pin date

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #309. Tools: `tools/rr3_offline.py` (v1) and `tools/rr3_debug_menu.py`
part `settings` (v5). Details:
[details/offline-mode-details.md](details/offline-mode-details.md).
Research: [analysis/offline-mode.md](../analysis/offline-mode.md).

**Status:** written 2026-11-09, emulator checks only
(`tools/tests/rr3_offline_test.py`,
`tools/tests/rr3_debug_menu_settings_test.py`). Not in a build, not tested
in game.

## What the player gets

Two entries in the debug menu's **PRR** category. Each one is kept in
`files/doc/debug_menu_settings.dat` (never in the game's saves) and takes
effect at the **next start**.

| Entry | What it does |
|---|---|
| **Offline (restart): ON/OFF** | ON: the game stops trying to reach any server. Off by default. |
| **Pin date (restart): Y/N** | Y: saves the game's current date and time. While Offline is ON, every start begins at that time. |

**Offline ON**, from the next start:

- no Cloudcell syncs, no server time (`/time`), no asset downloads, no
  Online Multiplayer connection and no key attestation: each request fails
  at once on the phone, so nothing waits on a timeout;
- the game shows EA's own no-network screens (leaderboards, ghosts, mail,
  friends, the OMP card and news say "unavailable", show connection
  prompts or stay empty);
- career, Time Trials and the Race Selector work as on a phone with no
  network. Assets already on the phone work; nothing new is downloaded.
- Time Trial times raced offline stay on the phone. They reach the
  leaderboards only if the game sends them again later on its own.

**Back online:** set Offline to OFF and restart. That start attests and
syncs like any other start (key attestation, #452). Your member id and
your PRR secret are never touched.

**Pin date** is for staying on one Weekly Time Trial without a date-pin
app. Turn it on (Y) while the WTT you want is live, early in its week. With
Offline ON, each start then begins at that moment; time runs normally
while you play, and the next start goes back to it. Online the pin is
ignored and the clock is the server's. Turning it off (N) goes back to the
phone's clock at the next start.

## For builders

```sh
python3 tools/rr3_debug_menu.py patch IN step1.so --limited   # settings v5 is the default
python3 tools/rr3_offline.py patch step1.so OUT
python3 tools/rr3_offline.py check OUT
```

- `rr3_offline.py` refuses a lib without `rr3_debug_menu.py` settings v5
  (the menu entry and the flag).
- Settings v5 can't go with `trim` v1 (both use `0xe2f40c..0xe2f478`);
  `--settings-version 4` writes v4, with no PRR entries.
- `rr3_build.py patches` shows `debug-menu=…settings@v5…` and `offline`.

## What it does not cover

- Java SDK traffic (EA's director, Glu, Firebase, ads). EA's and Glu's
  hosts are gone; blocking Firebase or ads would need an APK change.
- The OMP master's DNS lookup at start (a name lookup, not traffic to our
  server).
