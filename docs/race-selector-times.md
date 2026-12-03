# Race Selector: a best time per track and car (summary)

Every Debug Race Selector race reuses one debug event (18130), so without
this patch all tracks and cars share one Time Trial best (issue #41).
`tools/rr3_selector_times.py` gives each **track and car** its own best,
kept in a new file of ours,
`files/doc/race_selector_times.dat`. Detailed version:
[details/race-selector-times-details.md](details/race-selector-times-details.md)
(every detailed doc is in [`details/`](details/)).

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).
> The tool checks the bytes it changes and refuses a library where they
> don't match (it doesn't check the md5).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

**Status:** v3 written 2026-11-13 (issue #725). Checked in an emulator
(`tools/tests/rr3_selector_times_test.py`). **Not in any build yet, not
tested in game** (until Tom tests a build with it). v2 (2026-10-21, #106)
is in every build since b35 (`tables/builds.csv`).

**Why v3:** with v2, a selector Time Trial ended after the first lap every
time, even on a track and car already raced (Tom, b55). Two causes (#725):

- The leaderboard screens (TT loading screen, results screen) sync the
  player's own record with the server's row. CC sends no rows for event
  18130, so the game **reset the record** to "no time" each time. v3 skips
  that sync for event 18130 only.
- v2 wrote 0 as "never raced". The game stores a new best only if the old
  one is -1 ("no time") or slower, so a 0 was never replaced. v3 writes the
  game's own -1, and turns a 0 left by v2 into -1 when it loads an entry.
  Existing `race_selector_times.dat` files heal on their own (same file
  version 2).

v1 (2026-10-15, issue #48; in builds b25, b26, b30) kept a best per track,
but **every car on a track shared it**: its "car key" was the player's
skill, not the car (issue #106). v2 uses the current garage car's id. v2
doesn't read a v1 file (`race_selector_times.dat` version 1): its first
selector race starts the file again, empty.

## What it does

When you start a race from the selector, the patch:

1. keeps the result record of your last selector race (best time, best
   result) in `race_selector_times.dat`, under that race's track and car;
2. puts the record stored for the track and car you just picked into
   event 18130. If you never raced that track and car, the event starts
   empty ("no time", -1), as on a first Time Trial;
3. starts the race as before.

And for event 18130 only, the leaderboard screens no longer copy the
server's row over your own record (v3). Other events are not changed.

The car is your current car (the one set with "Set As Current Car"). The
loading screen best, the Time Trial `best` patch and the results screen
then all show this track and car's best.

Ghosts are **not** per track and car: all selector tracks still share one
ghost of your own (`replays/event_18130_member_0.replay`), so on another
track the ghost car and the live delta can be wrong (expected, not
tested; [analysis/leaderboard-ghosts.md](../analysis/leaderboard-ghosts.md)
section 6). Low priority for now (Tom, 2026-10-21).

The game save only ever holds the record of the last selector race, as it
does now. The first selector race after installing drops the old shared
best (it mixed all tracks anyway).

## Use

Needs a library with the Debug Race Selector (`rr3_debug_menu.py`, part
`race`). Works next to the other patches; its code
goes after the Time Trial `best` code.

```sh
python3 tools/rr3_selector_times.py check libRealRacing3.so
python3 tools/rr3_selector_times.py patch libRealRacing3.so libRealRacing3.new.so
python3 tools/rr3_selector_times.py list race_selector_times.dat
```

`list` shows the stored records (track id, car id, best time); it also
reads a version 1 file. `patch` replaces v1 or v2 with v3;
`--version 2` or `--version 1` writes an older version, for tests only. Remove the
patch with `patch IN OUT --restore`. Then, as with every library patch, the
APK has to be rebuilt and re-signed ([patched-library.md](patched-library.md)).

## Limits

- Leaderboard uploads still say event 18130 for every track.
  `rr3_cc_server.py` v5.5 drops them (issue #153): selector races never
  reach our leaderboards; the bests stay on the phone. That's why the
  in-game selector board is empty, and why v3 stops the game from syncing
  the record with it.
- Up to 1024 track and car pairs; after that, new pairs are not kept.
- Track ids are the game's own numbers; `list` doesn't show names yet. Car
  ids are those of `tables/car-index.csv`.
- Ghosts: see "What it does".

---

Detailed version: [details/race-selector-times-details.md](details/race-selector-times-details.md).
