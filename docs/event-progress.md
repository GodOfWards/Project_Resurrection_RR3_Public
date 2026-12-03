# Reset event progress (summary)

Reset single events, whole series or tiers, or everything except chosen
series, so they can be raced again from 0 % with the "new" badge. Save
edit (confirmed in game) or, with `trim` v13, from the debug menu (not
tested in game). Detailed version:
[details/event-progress-details.md](details/event-progress-details.md) (every detailed doc is in [`details/`](details/)).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## From the debug menu (no PC)

Builds with the limited debug menu `trim` v13 (`rr3_debug_menu.py`, issue
#1139, not tested in game) reset events in the game itself:

1. Back up `files/doc/character.2.dat` (the reset can't be undone).
2. Open the debug menu (three quick taps in a screen corner).
3. **Career › Super Group › [group] › [series] › Reset Events**: every event
   of that series goes back to not raced, last to first. For a limited-time
   series, WTT or TTC: **LTS** (or **Time Trials › WTT / TTC**) › [series] ›
   **Reset Events**.

It resets a whole series (no single event), keeps the series unlocked in
the save and leaves the "new" badge off. Trophy rewards are probably paid
again when you race the events again. In trimmed builds Reset Events never
completes events; the full menu keeps EA's Set Progress slider (0 %
resets, more completes). Details:
[details/event-progress-details.md#debug-menu-reset-events-trim-v13](details/event-progress-details.md#debug-menu-reset-events-trim-v13).

## Steps (save edit, on a PC)

1. Copy `files/doc/character.2.dat` off the phone (game closed); keep the
   original. See [save-file.md](save-file.md).
2. Find what to reset:
   ```sh
   python3 tools/rr3_events.py list character.2.dat --recent 10   # last played events
   python3 tools/rr3_events.py series character.2.dat             # played events per series
   grep -i "le mans" tables/event-index.csv                         # any event or series
   ```
   The tools read the save key from your own lib: `--lib LIB` (your
   `libRealRacing3.so`, `.gz` fine) or `export RR3_LIB=LIB` once; a key file
   works too (`--key-file FILE` / `RR3_KEY_FILE`). Without either they use
   `game/develified-libRealRacing3.so.gz` if it is there, else stop with one
   line saying what to supply.
3. Reset into a new file, one of:
   ```sh
   python3 tools/rr3_events.py reset character.2.dat out.dat --event 34325
   python3 tools/rr3_events.py reset character.2.dat out.dat --series 507
   python3 tools/rr3_events.py reset character.2.dat out.dat --tier 103645
   python3 tools/rr3_events.py reset character.2.dat out.dat --all --keep-series 732
   ```
4. Rename `out.dat` to `character.2.dat`, put it back in `files/doc/`,
   start the game.

Series stay unlocked; only results and completion are cleared.

---

Detailed version: [details/event-progress-details.md](details/event-progress-details.md). Every detailed doc is in
[`details/`](details/).
