# Manual gearbox for touch players

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Tool: `tools/mods/rr3_gearbox.py` (v2, issue #955). Details:
[details/gearbox-details.md](details/gearbox-details.md). Research:
[analysis/touch-shift-zones.md](../analysis/touch-shift-zones.md),
[analysis/manual-transmission.md](../analysis/manual-transmission.md),
[analysis/philoufox-lib.md](../analysis/philoufox-lib.md) (v15j).

**Credit:** based on PhilouFox's mod (Discord, 2026-11-19); re-made by
Project Resurrection.

**Status:**
- v1 (2026-11-24) is in b61-stable and **does nothing**: tested 2026-11-25,
  "the game stays on automatic in every layout", "just brake". Two bugs:
  the game skips its mode update while the car is in Auto, before v1's
  hook, so manual was never set ([details §5.4](details/gearbox-details.md));
  and the zones read the screen size one pointer short, so no touch was
  ever a zone (details §5.3).
- v2 (2026-11-25) sets manual before that test and reads the screen size
  as the game does. It is in b62-stable, and **the bots can't move** with
  Manual on (2026-11-28): it put every car in manual, AI cars included,
  and nobody shifts for them ([details §5.4](details/gearbox-details.md)).
- v3 (2026-11-28) sets manual for the player's car only. Emulator checks
  (`tools/tests/rr3_gearbox_test.py`); **not tested in game**. No build has
  it.

## What it does

- **Settings › Display › HUD** gets a **Transmission** switch: **Auto** /
  **Manual** (PhilouFox's layout: the HUD rows move up, the switch goes
  below them). The choice is kept in our own file
  `files/doc/gearbox.dat`, not in the game save.
- With **Manual** and a **tilt** control method (Tilt A, Tilt B, Tilt C,
  Tilt C flipped), the player's car has a manual gearbox, and invisible
  zones on the screen shift up and down. One tap = one shift.
- AI cars stay automatic. Wheel A/B and Buttons players stay automatic
  (they steer with their thumbs). Drag races keep their own paddles.

### The zones

Screen fractions, x from the left, y from the top:

| Control method | Upshift | Downshift |
|---|---|---|
| Tilt A, Tilt C, Tilt C flipped | right strip x 80–100 %, top half (y 0–50 %) | right strip x 80–100 %, bottom half (y 50–100 %) |
| Tilt B | middle x 29–71 %, y 42–70 % | middle x 29–71 %, y 70–98 % |

A finger that starts in a zone shifts and presses no pedal. Elsewhere the
pedals are as before: Tilt A brakes anywhere left of the strip; Tilt C
keeps its 2/3 brake and 1/3 gas (left of the strip); Tilt B keeps its
left / right pedal halves around the middle zones. A touch that hits a
button of the race controls stays that button; whether other HUD buttons
(pause, camera) sit in a zone is not known yet (test 10).

Shifting follows the game's own manual mode (the one controllers use):
no upshift past the top gear, a downshift is refused if the engine would
over-rev, 1st → neutral → 1st. A tap while a shift is still going is
ignored.

## Make it

Lib (all three parts by default: `switch`, `zones`, `mode`):

```sh
python3 tools/mods/rr3_gearbox.py check LIB
python3 tools/mods/rr3_gearbox.py patch IN OUT [--parts switch,zones,mode] [--restore]
```

`patch` on a lib with v1 (b61) upgrades it to v2; `--version 1` writes
v1, for testing only.

GUI file (the switch itself; without it the lib changes nothing on
screen and Manual can't be picked):

```sh
python3 tools/mods/rr3_gearbox.py gui out
python3 tools/mods/rr3_gearbox.py gui-check FILE
```

`gui` reads EA's `DisplayMenu.gui` from `game/gui/DisplayMenu.gui` (md5
`ed4df075720067b48a828c084b3866eb`; `--gui` for another path) and writes
`out/gui/processed/DisplayMenu.gui`, byte for byte PhilouFox's file (md5
`71c4ff842a19708d8c0bd2c34e8c5544`). It goes to the phone like the splash
layouts ([splash-logo.md](splash-logo.md)): into
`Android/data/com.ea.games.r3_row/files/.depot/` under the same path, or
served from the server's `assets/` folder (asset update).

Phones without the new file (EA's layout, iPhones) have no switch: the
game stays automatic for them.

## Test in game (#259)

Needs a build with `gearbox@v2` and the new `DisplayMenu.gui` (only when
Tom asks for one). The zones are invisible: nothing is drawn, tap the
places in the table above.

1. Settings › Display › HUD: the rows sit higher and Transmission
   (Auto / Manual) is below them. It starts on Auto.
2. Switch to Manual, leave the game, restart: still Manual
   (`files/doc/gearbox.dat` exists, 12 bytes).
3. Tilt A, Manual, a career race: the car stays in gear; tap the top
   right → up one gear; bottom right → down one gear. The rest of the
   screen still brakes.
4. Tilt C and Tilt C flipped: same zones; brake/gas left of the strip.
5. Tilt B: the two middle zones shift; the left and right halves still
   brake and accelerate.
6. Downshift at high revs: refused (stays in gear). Downshift from 1st:
   neutral; upshift: back to 1st.
7. Wheel A/B, Buttons with Manual on: automatic, no zones.
8. AI cars shift normally (no car stuck in one gear).
9. Drag race: its own paddles work as before.
10. HUD buttons (pause, camera, mirror) inside a zone: do they still
    work, and does a tap there also shift?
11. Auto again: automatic gearbox, the zones are pedals again.
12. Hitting a wall in Manual: can the car reverse (brake while stopped)?
    Not traced; see the details' open points.
